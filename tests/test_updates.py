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

    def test_cancelled_download(self):
        stop = threading.Event()
        stop.set()
        with self.assertRaises(InterruptedError):
            updates.stage(str(self.source), self.data, stop)
        self.assertIsNone(self.channel.active())


if __name__ == "__main__":
    unittest.main()
