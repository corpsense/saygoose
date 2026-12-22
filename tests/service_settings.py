"""Temporary settings transaction against synthetic SQLite and simulated Windows services."""
from pathlib import Path
import os
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

src = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(src))
lab = tempfile.TemporaryDirectory()
for k in list(os.environ):
    if k.endswith("_HOME"):
        del os.environ[k]
for k in ("TEMP", "TMP", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "HOME"):
    os.environ[k] = lab.name
sys.modules["sounddevice"] = Mock()

from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon
import audio, channel, cloud, hub, main, models, native, settings, storage

assert storage.ROOT.parent == Path(lab.name)
assert Path(main.__file__).parent == src and Path(native.__file__).parent == src
app = QApplication([])
app.setQuitOnLastWindowClosed(False)


class Registry:
    HKEY_CURRENT_USER, REG_SZ, KEY_READ, KEY_SET_VALUE = 1, 2, 4, 8

    def __init__(self):
        self.value = None
        self.writes = 0

    def CreateKey(self, root, path, *args):
        assert root == 1 and path.endswith("\\Run")
        return self

    OpenKey = CreateKey

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def QueryValueEx(self, handle, name):
        assert handle is self and name == "FlowVoice"
        if self.value is None:
            raise FileNotFoundError
        return self.value

    def SetValueEx(self, handle, name, unused, kind, value):
        assert handle is self and name == "FlowVoice"
        self.writes += 1
        self.value = value, kind

    def DeleteValue(self, handle, name):
        self.QueryValueEx(handle, name)
        self.writes += 1
        self.value = None


class Services(unittest.TestCase):
    def setUp(self):
        self.reg = Registry()
        self.enterContext(patch.object(native, "winreg", self.reg))

    def test_foreign_startup_never_replaced_or_deleted(self):
        command = f'"{channel.BASE / "Flow.exe"}" --tray'
        for value in (('"C:\\Elsewhere\\Flow.exe" --tray', 2), (command + " --extra", 2),
                      (command, 7), ("", 2), (123, 2)):
            for enabled in (True, False):
                self.reg.value = value
                with self.subTest(kind=value[1], enabled=enabled):
                    with self.assertRaises(OSError):
                        native.autostart(enabled)
                    self.assertEqual(value, self.reg.value)
                    self.assertFalse(self.reg.writes)

    def test_reversible_own_command(self):
        old = f'"{channel.BASE / "Flow.exe"}" --tray', 2
        for value in [old, None, (f'"{channel.BASE / ".tools/py/pythonw.exe"}" "{channel.BASE / "main.py"}" --tray', 2)]:
            self.reg.value = value
            revert = native.autostart(value is None)
            self.assertNotEqual(self.reg.value, value)
            revert()
            self.assertEqual(self.reg.value, value)
        self.reg.value = None
        native.autostart(False)
        native.autostart(True)
        command = self.reg.value
        native.autostart(True)
        self.assertEqual(command, self.reg.value)
        native.autostart(False)
        self.assertIsNone(self.reg.value)

    def test_intervening_change_during_recovery_remains_intact(self):
        revert = native.autostart(True)
        different = ("other", 2)
        self.reg.value = different
        with self.assertRaises(OSError):
            revert()
        self.assertEqual(self.reg.value, different)


class SettingsCommit(unittest.TestCase):
    def setUp(self):
        audio.sd.default.device = (0, 0)
        self.reg = Registry()
        self.sample = "synthetic-old"
        self.writes = []
        self.reads = 0
        self.fail_key = False
        self.mutate = False
        self.enterContext(patch.object(native, "winreg", self.reg))
        for obj, name, value in ((audio, "devices", {"USB": 0}), (hub, "panel_is_light", True),
                 (QSystemTrayIcon, "show", None), (main.Flow, "warm", None), (models, "ready", True),
                 (models, "cuda_installed", False), (native, "Hotkeys", Mock())):
            self.enterContext(patch.object(obj, name, return_value=value))
        self.warning = self.enterContext(patch.object(QMessageBox, "warning", return_value=QMessageBox.Ok))
        self.enterContext(patch.object(cloud, "key", self.get_key))
        self.enterContext(patch.object(cloud, "set_key", self.set_key))
        for obj, method in ((native.u, "SendInput"), (audio.sd, "InputStream"), (models, "download"),
                            (cloud, "post")):
            self.enterContext(patch.object(obj, method, side_effect=AssertionError(method)))
        folder = self.enterContext(tempfile.TemporaryDirectory(dir=lab.name))
        self.store = storage.Store(Path(folder))
        self.addCleanup(self.store.db.close)
        self.store.save({"ui": "en", "updates": False, "auto_apply": False, "mic": "USB", "startup": False})
        self.w = main.Flow(self.store)
        self.addCleanup(self.close_test)
        self.dlg = settings.Settings(self.w)
        self.before = self.store.cfg.copy()

    def choose_unused_model(self):
        choice = self.dlg.controls["model"]
        self.assertNotEqual(self.store.cfg["model"], "tiny")
        choice.setCurrentIndex(choice.findData("tiny"))
        self.assertTrue(self.dlg.removebtn.isEnabled())
        self.enterContext(patch.object(QMessageBox, "question", return_value=QMessageBox.Yes))

    def test_model_removal_keeps_links_and_their_targets_untouched(self):
        self.choose_unused_model()
        folder = storage.MODELS / "tiny"
        for target in (storage.MODELS.parent, storage.MODELS, folder, folder / "model.bin"):
            for kind in ("is_symlink", "is_junction"):
                with self.subTest(target=target.name, kind=kind), patch.object(
                    Path, kind, lambda p: p == target
                ), patch.object(Path, "unlink") as remove:
                    self.dlg.remove()
                    remove.assert_not_called()
                    self.assertIn("Could not", self.dlg.info.text())

    def test_model_removal_while_previous_download_is_stopping(self):
        self.choose_unused_model()
        with models._download_locks["tiny"], patch.object(Path, "unlink") as remove:
            self.dlg.remove()
            remove.assert_not_called()
            self.assertIn("Could not", self.dlg.info.text())
        with patch.object(Path, "unlink", autospec=True) as remove:
            self.dlg.remove()
            self.assertEqual({call.args[0] for call in remove.call_args_list},
                             {storage.MODELS / "tiny" / name for name in models.FILES})

    def test_model_low_space_fails_before_weight_transfer_and_honors_saved_parts(self):
        import hashlib
        import json
        import threading
        self.assertTrue(storage.MODELS.is_relative_to(Path(lab.name)))
        folder = storage.MODELS / "tiny"
        folder.mkdir(parents=True, exist_ok=True)
        files = {"config.json": b"{}", "tokenizer.json": b"[]", "model.bin": b"0123456789"}
        revision = "d90ca5fe260221311c53c58e660288d3deb8d356"
        entries = [{"rfilename": name, "size": len(data)} for name, data in files.items()]
        entries[-1]["lfs"] = {"sha256": hashlib.sha256(files["model.bin"]).hexdigest()}
        metadata = json.dumps({"sha": revision, "siblings": entries}).encode()
        with patch.object(models.shutil, "disk_usage", return_value=SimpleNamespace(free=14)):
            with patch.object(models, "fetch", side_effect=[metadata, *files.values()]) as get:
                with self.assertRaises(OSError) as exc:
                    models._download(None, "tiny", lambda _: None, threading.Event())
                self.assertEqual(get.call_count, 1)
                self.dlg.downloaded(type(exc.exception).__name__)
                self.assertIn("space", self.dlg.info.text().lower())
                self.assertNotIn("connection", self.dlg.info.text().lower())
            # 14 bytes are enough with the full 10-byte part already on disk.
            part = folder / (revision + "-0.chunk")
            part.write_bytes(files["model.bin"])
            with patch.object(models, "fetch", side_effect=[metadata, b"{}", b"[]"]) as get:
                models._download(None, "tiny", lambda _: None, threading.Event())
                self.assertEqual(get.call_count, 3)
                self.assertEqual((folder / "model.bin").read_bytes(), files["model.bin"])

    def close_test(self):
        self.store.db.set_authorizer(None)
        self.dlg.deleteLater()
        self.w.shutdown()
        self.w.pipe.worker.shutdown(wait=True)
        self.w.deleteLater()
        app.processEvents()

    def get_key(self):
        self.reads += 1
        return self.sample

    def set_key(self, val):
        if self.fail_key:
            raise OSError("not for display")
        self.writes.append(val)
        self.sample = val

    def change(self):
        self.dlg.controls["startup"].setChecked(True)
        self.dlg.secret.setText("synthetic-new")

    def denied(self):
        self.assertIsNone(self.reg.value)
        self.assertEqual(self.sample, "synthetic-old")
        self.assertEqual(self.store.cfg, self.before)
        self.assertEqual(self.dlg.result(), 0)
        self.warning.assert_called_once()
        message = self.warning.call_args.args[2]
        self.assertNotIn("synthetic", message)
        self.assertNotIn("not for display", message)
        self.assertFalse(self.store.db.in_transaction)

    def test_unrelated_change_no_credential_or_autostart_access(self):
        self.dlg.save()
        self.assertFalse(self.reads or self.writes or self.reg.writes)
        self.assertEqual(self.dlg.result(), 1)

    def test_write_failure_before_services(self):
        self.change()
        self.store.db.execute("PRAGMA query_only=ON")
        self.dlg.save()
        self.denied()
        self.assertEqual(self.writes, [])
        self.assertFalse(self.reg.writes)

    def test_failed_commit_restores_services(self):
        self.change()
        def deny(op, argument, *other):
            if op == sqlite3.SQLITE_TRANSACTION and argument == "COMMIT":
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        self.store.db.set_authorizer(deny)
        self.dlg.save()
        self.store.db.set_authorizer(None)
        self.denied()
        self.assertEqual(self.writes, ["synthetic-new", "synthetic-old"])

    def test_failed_deletion_restores_old_key(self):
        self.dlg.forget.setChecked(True)
        with patch.object(self.store, "_prune", side_effect=sqlite3.OperationalError):
            self.dlg.save()
        self.denied()
        self.assertFalse(self.writes)

    def test_credential_failure_does_not_change_startup(self):
        self.change()
        self.fail_key = True
        self.dlg.save()
        self.denied()

    def test_foreign_value_prevents_key_change(self):
        self.change()
        original = ("foreign", 2)
        self.reg.value = original
        self.dlg.save()
        self.assertEqual(self.reg.value, original)
        self.assertEqual(self.writes, [])
        self.assertEqual(self.store.cfg, self.before)
        self.assertEqual(self.dlg.result(), 0)

    def test_successful_save_and_reopen(self):
        self.change()
        self.dlg.save()
        self.assertEqual(self.dlg.result(), 1)
        self.assertEqual(self.writes, ["synthetic-new"])
        self.assertTrue(self.reg.value)
        other = storage.Store(self.store.root)
        self.addCleanup(other.db.close)
        self.assertTrue(other.cfg["startup"])
        self.assertFalse(any("synthetic-new" in str(tuple(row)) for row in other.db.execute("SELECT * FROM prefs")))


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2)
    finally:
        lab.cleanup()
