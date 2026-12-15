"""Signed incremental updates. All keys and application files are temporary."""

import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import storage
import updates


class Preferences(unittest.TestCase):
    def test_enable_github_once_and_remember_opt_out(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            db = storage.Store(root)
            initial = db.cfg.copy()
            db.save({"updates": False, "auto_apply": False, "update_source": ""})
            db.db.execute("PRAGMA user_version=2")
            db.db.close()
            db = storage.Store(root)
            migrated = db.cfg.copy()
            db.save({"updates": False, "auto_apply": False})
            db.db.close()
            db = storage.Store(root)
            db.db.close()
            self.assertTrue(initial["updates"] and initial["auto_apply"])
            self.assertTrue(
                initial["update_source"].startswith("https://raw.githubusercontent.com/")
            )
            self.assertTrue(migrated["updates"] and migrated["auto_apply"])
            self.assertFalse(db.cfg["updates"] or db.cfg["auto_apply"])


class Incremental(unittest.TestCase):
    def setUp(self):
        import channel

        self.channel = channel
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = self.base = Path(tmp.name) / "app"
        base.mkdir()
        self.source = base.parent / "release"
        self.source.mkdir()
        self.key = Ed25519PrivateKey.generate()
        (base / "release.pub").write_text(self.key.public_key().public_bytes_raw().hex())
        for name in channel.FILES:
            (base / name).write_bytes(b"# unchanged")
            (self.source / name).write_bytes(b"# unchanged")
        (self.source / "updates.py").write_bytes(b'VERSION = "9.0.0"')
        self.enterContext(patch.object(channel, "BASE", base))
        self.enterContext(patch.object(updates, "APP", base))
        self.enterContext(patch.object(updates, "INSTALLED", True))
        self.data = channel.describe(self.source, "9.0.0")
        self.sign()

    def sign(self):
        self.data["signature"] = self.key.sign(self.channel.message(self.data)).hex()
        (self.source / "release.json").write_text(json.dumps(self.data))

    def stage(self):
        return updates.stage(str(self.source), self.data, threading.Event())

    def test_only_changed_files_and_activation_on_exit(self):
        self.assertEqual(updates.latest(str(self.source)), self.data)
        (self.source / "main.py").unlink()  # No download of an unchanged file.
        pending = self.stage()
        self.assertIsNone(self.channel.active())
        updates.launch(pending, self.data, True)
        self.assertEqual(self.channel.active(), pending)
        self.assertEqual((self.base / "updates.py").read_bytes(), b"# unchanged")
        (pending / "updates.py").write_bytes(b"changed")
        self.assertIsNone(self.channel.active())

    def test_second_update_preserves_active_version_while_staging(self):
        first = self.stage()
        updates.launch(first, self.data, True)
        (self.source / "updates.py").write_bytes(b'VERSION = "9.0.1"')
        self.data = self.channel.describe(self.source, "9.0.1")
        self.sign()
        with patch.object(updates, "APP", first):
            second = self.stage()
            self.assertEqual(self.channel.active(), first)
            updates.launch(second, self.data, True)
        self.assertEqual(self.channel.active(), second)
        self.channel.clean_previous(second)
        self.assertFalse((first / "studio.png").exists())

    def upgrade_twice(self):
        first = self.stage()
        updates.launch(first, self.data, True)
        (self.source / "updates.py").write_bytes(b'VERSION = "9.0.1"')
        self.data = self.channel.describe(self.source, "9.0.1")
        self.sign()
        with patch.object(updates, "APP", first):
            second = self.stage()
            updates.launch(second, self.data, True)
        self.enterContext(patch.object(updates, "APP", second))
        self.enterContext(patch.object(updates, "VERSION", "9.0.1"))
        return first, second

    def test_explicit_rollback_and_reject_wrong_version(self):
        first, second = self.upgrade_twice()
        self.assertEqual(updates.rollback_version(), "9.0.0")
        with self.assertRaises(ValueError):
            updates.rollback("8.0.0")
        self.assertEqual(self.channel.active(), second)
        updates.rollback("9.0.0")
        self.assertEqual(self.channel.active(), first)
        self.assertIsNone(updates.rollback_version())

    def test_rollback_rechecks_signed_previous(self):
        first, second = self.upgrade_twice()
        self.assertEqual(updates.rollback_version(), "9.0.0")
        (first / "native.py").write_bytes(b"tampered")
        self.assertIsNone(updates.rollback_version())
        with self.assertRaises(ValueError):
            updates.rollback("9.0.0")
        self.assertEqual(self.channel.active(), second)

    def test_revert_to_verified_installation(self):
        base_data = self.channel.describe(self.base, "8.0.0")
        base_data["signature"] = self.key.sign(self.channel.message(base_data)).hex()
        (self.base / "flow.original").write_text(json.dumps(base_data))
        second = self.stage()
        updates.launch(second, self.data, True)
        with patch.object(updates, "APP", second), patch.object(updates, "VERSION", "9.0.0"):
            self.assertEqual(updates.rollback_version(), "8.0.0")
            (self.base / "native.py").write_bytes(b"unsafe")
            self.assertIsNone(updates.rollback_version())
            (self.base / "native.py").write_bytes(b"# unchanged")
            updates.rollback("8.0.0")
            self.assertIsNone(self.channel.active())
            self.assertFalse((self.base / "flow.active").exists())

    def test_keep_only_one_previous_delta(self):
        first, second = self.upgrade_twice()
        (self.source / "updates.py").write_bytes(b'VERSION = "9.0.2"')
        self.data = self.channel.describe(self.source, "9.0.2")
        self.sign()
        third = self.stage()
        self.assertTrue(first.exists())
        updates.launch(third, self.data, True)
        self.assertTrue(second.is_dir())
        self.assertFalse(first.exists())
        with patch.object(updates, "APP", third), patch.object(updates, "VERSION", "9.0.2"):
            self.assertEqual(updates.rollback_version(), "9.0.1")
            updates.rollback("9.0.1")
        self.assertEqual(self.channel.active(), second)

    def test_recheck_on_quit(self):
        staged = self.stage()
        (staged / "main.py").write_text("modified")
        with self.assertRaises(ValueError):
            updates.launch(staged, self.data, True)
        self.assertIsNone(self.channel.active())

    def test_no_partial_or_corrupt_installation(self):
        (self.source / "updates.py").write_bytes(b"bad")
        with self.assertRaises(ValueError):
            self.stage()
        self.assertIsNone(self.channel.active())

    def test_reject_unsigned_changes_and_unsafe_names(self):
        self.data["version"] = "9.0.1"
        with self.assertRaises(InvalidSignature):
            self.stage()
        self.data["files"]["../flow.sqlite"] = self.data["files"].pop("main.py")
        self.sign()
        with self.assertRaises(ValueError):
            self.stage()

    def test_current_or_older_version_is_ignored(self):
        for version in (updates.VERSION, "1.0.0"):
            self.data["version"] = version
            self.sign()
            self.assertIsNone(updates.latest(str(self.source)))

    def web_fixture(self, *answers):
        from contextlib import contextmanager
        import httpx2 as http

        queue = iter(answers)
        urls = []

        @contextmanager
        def respond(method, url, **kwargs):
            urls.append(url)
            self.assertEqual(method, "GET")
            self.assertFalse(kwargs["follow_redirects"])
            response = next(queue)
            if isinstance(response, int):
                yield http.Response(response, request=http.Request("GET", url))
            else:
                from unittest.mock import Mock
                yield Mock(iter_raw=lambda **kw: iter(response))

        self.enterContext(patch.object(http, "stream", respond))
        return urls

    def test_disconnect_overwrites_partial_file_on_retry(self):
        import httpx2 as http

        def interrupted():
            yield b"old"
            raise http.ReadError("connection lost")

        expected = (self.source / "updates.py").read_bytes()
        urls = self.web_fixture(interrupted(), [expected])
        pending = updates.stage(self.channel.SOURCE, self.data, threading.Event())
        self.assertEqual((pending / "updates.py").read_bytes(), expected)
        self.assertEqual(len(urls), 2)
        self.assertIsNone(self.channel.active())

    def test_stale_github_file_gets_one_digest_specific_retry(self):
        expected = (self.source / "updates.py").read_bytes()
        urls = self.web_fixture([b"?" * len(expected)], [expected])
        updates.stage(self.channel.SOURCE, self.data, threading.Event())
        url = self.channel.SOURCE + "/updates.py"
        self.assertEqual(urls, [url, url + "?sha256=" + self.data["files"]["updates.py"]["sha256"]])

    def test_repeated_mismatch_never_activates(self):
        urls = self.web_fixture([b"X" * 200], [b"bad"])
        with self.assertRaises(ValueError):
            updates.stage(self.channel.SOURCE, self.data, threading.Event())
        self.assertEqual(len(urls), 2)
        self.assertIsNone(self.channel.active())
        folder = self.channel.directory(self.data)
        self.assertFalse((folder / "updates.py").exists())
        self.assertTrue(all(f.name in self.channel.FILES for f in folder.iterdir()))

    def test_cancel_during_retry_delay(self):
        stop = threading.Event()
        urls = self.web_fixture(503)
        with patch.object(stop, "wait", return_value=True) as wait:
            with self.assertRaises(InterruptedError):
                updates.stage(self.channel.SOURCE, self.data, stop)
        wait.assert_called_once()
        self.assertEqual(len(urls), 1)
        self.assertIsNone(self.channel.active())

    def test_temporary_gateway_error_then_valid_manifest(self):
        urls = self.web_fixture(502, [(self.source / "release.json").read_bytes()])
        self.assertEqual(updates.latest(self.channel.SOURCE), self.data)
        self.assertEqual(urls, [self.channel.SOURCE + "/release.json"] * 2)

    def test_custom_source_failure_and_invalid_signature_are_final(self):
        import httpx2 as http

        source = "https://example.invalid/app"
        bad = dict(self.data, signature="00" * 64)
        urls = self.web_fixture(404, [json.dumps(bad).encode()], [b"bad"])
        with self.assertRaises(http.HTTPStatusError):
            updates.latest(source)
        with self.assertRaises(InvalidSignature):
            updates.latest(self.channel.SOURCE)
        with self.assertRaises(ValueError):
            updates.stage(source, self.data, threading.Event())
        self.assertEqual(len(urls), 3)
        self.assertIsNone(self.channel.active())

    def test_manifest_retry_cannot_trust_previous_partial_bytes(self):
        import httpx2 as http

        def interrupted():
            yield b'{"'
            raise http.RemoteProtocolError("short body")

        urls = self.web_fixture(interrupted(), [(self.source / "release.json").read_bytes()])
        self.assertEqual(updates.latest(self.channel.SOURCE), self.data)
        self.assertEqual(len(urls), 2)

    def test_invalid_manifest_is_not_retried(self):
        urls = self.web_fixture([b"?" * 32769], [b"invalid"])
        for _ in range(2):
            with self.assertRaises(ValueError):
                updates.latest(self.channel.SOURCE)
        self.assertEqual(len(urls), 2)

    def test_cancelled_check_starts_no_network_request(self):
        stop = threading.Event()
        stop.set()
        urls = self.web_fixture()
        with self.assertRaises(InterruptedError):
            updates.latest(self.channel.SOURCE, stop)
        self.assertEqual(urls, [])

    def test_cancelled_download(self):
        stop = threading.Event()
        stop.set()
        with self.assertRaises(InterruptedError):
            updates.stage(str(self.source), self.data, stop)
        self.assertIsNone(self.channel.active())


if __name__ == "__main__":
    unittest.main()
