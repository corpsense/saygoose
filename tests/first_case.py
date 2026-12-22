"""First letter selector. Optional argument points to the staged app directory."""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
src = ROOT / "app"
sys.path.insert(0, str(src))
lab = tempfile.TemporaryDirectory()
for name in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "HOME", "USERPROFILE", "HF_HOME"):
    os.environ[name] = lab.name
for key in list(os.environ):
    if key.endswith('_HOME') and key != 'HF_HOME':
        os.environ.pop(key)
os.environ.update(QT_QPA_PLATFORM="offscreen", HF_HUB_OFFLINE="1",
                  SAYGOOSE_HOME=str(Path(lab.name)/"db"))
sys.modules["sounddevice"] = Mock()

from PySide6.QtWidgets import QApplication, QWidget, QMessageBox
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
import numpy as np
import audio, cloud, editing, hub, main, native, pipeline, settings, storage

assert storage.ROOT.parent == Path(lab.name)
assert all(Path(m.__file__).parent == src for m in (editing, main, storage, settings))
Client = next(c for c in vars(main).values() if isinstance(c, type) and hub.Hub in c.__bases__)
app = QApplication([])
app.setQuitOnLastWindowClosed(False)
audio.sd.InputStream.side_effect = AssertionError("Unexpected capture")
audio.sd.default.device = (-1, -1)


class FirstCase(unittest.TestCase):
    def config(self, **kw):
        return dict(storage.DEFAULTS, **kw)

    def test_only_first_letter(self):
        for raw, upper, lower in [
            ("привет, API! Дальше.", "Привет, API! Дальше.", "привет, API! Дальше."),
            ("«Ёж» и NASA.", "«Ёж» и NASA.", "«ёж» и NASA."),
            ("— hello SayGoose!", "— Hello SayGoose!", "— hello SayGoose!"),
            ("...123", "...123.", "...123."),
            ("🪿 Hello! Next.", "🪿 Hello! Next.", "🪿 hello! Next."),
        ]:
            for mode, expected in (("upper", upper), ("lower", lower)):
                with self.subTest(raw=raw, mode=mode):
                    self.assertEqual(editing.process(raw, self.config(first_case=mode),
                                                     "", [], []), (expected, False))
        self.assertEqual(editing.initial_case('  «привет»', 'upper'), '  «Привет»')
        legacy = self.config()
        del legacy["first_case"]
        self.assertEqual(editing.process("welcome.", legacy, "", [], []), ("Welcome.", False))

    def test_cloud(self):
        cfg = self.config(local=False, edit="openai", first_case="lower")
        with patch.object(cloud, "edit", return_value="Hello World."):
            self.assertEqual(editing.process("Hello World", cfg, "", [], []), ("hello World.", False))
        with patch.object(cloud, "edit", side_effect=TimeoutError):
            self.assertEqual(editing.process("Hello World", cfg, "", [], []), ("Hello World", True))

    def test_protected(self):
        cfg = self.config(first_case="lower")
        for raw in ("https://example.org/aB", "User@example.org", "`Example`"):
            self.assertEqual(editing.process(raw, cfg, "", [], []), (raw, False))
        for address in ("https://example.org/aB", "User@example.org", "`Example`"):
            phrase = address + " with more text."
            for mode in ("upper", "lower"):
                opts = self.config(first_case=mode)
                self.assertEqual(editing.process(phrase, opts, "", [], []), (phrase, False))
                with patch.object(cloud, "edit", return_value=phrase):
                    self.assertEqual(editing.process(phrase, dict(opts, edit="openai", local=False),
                                                     "", [], []), (phrase, False))
        for kind in (dict(style="code"), dict(edit="off"),
                     dict(context=True, formats={"custom": ["verbatim"]})):
            self.assertEqual(editing.process("Keep", dict(cfg, **kind), "custom", [], []),
                             ("Keep", False))
        term = {"phrase": "test", "value": "Keep", "scope": ""}
        self.assertEqual(editing.process("test", cfg, "", [], [term]), ("Keep", False))
        self.assertEqual(editing.process("test one", cfg, "", [term], []), ("Keep one.", False))

    def test_settings(self):
        for ui in ("ru", "en"):
            owner = QWidget()
            owner.keys, owner.clear_history = Mock(), Mock()
            owner.dark = ui == "ru"
            import visual
            app.setStyleSheet(visual.theme(owner.dark))
            folder = Path(lab.name)/ui
            owner.store = db = storage.Store(folder)
            self.addCleanup(db.db.close)
            db.save(dict(ui=ui, updates=False))
            db.db.close()
            owner.store = db = storage.Store(folder)
            self.addCleanup(db.db.close)
            with patch.object(audio, "devices", return_value={}), \
                 patch.object(QMessageBox, "warning", side_effect=AssertionError), \
                 patch.object(native, "autostart", side_effect=AssertionError), \
                 patch.object(cloud, "key", side_effect=AssertionError), \
                 patch.object(cloud, "set_key", side_effect=AssertionError):
                dialog = settings.Settings(owner, 3)
                dialog.resize(720, 468)
                dialog.show()
                QTest.qWait(20)
                box = dialog.controls["first_case"]
                self.assertEqual(dialog.pages.currentWidget().horizontalScrollBar().maximum(), 0)
                self.assertTrue(box.isVisible())
                self.assertEqual(box.currentData(), "upper")
                self.assertEqual(box.currentText(), "А · Заглавная" if ui == "ru" else "A · Uppercase")
                self.assertEqual(box.count(), 2)
                QTest.keyClick(box, Qt.Key_Down)
                self.assertEqual(dialog.values()["first_case"], "lower")
                dialog.controls["edit"].setCurrentIndex(0)
                self.assertFalse(box.isVisible())
                dialog.controls["edit"].setCurrentIndex(1)
                self.assertEqual(dialog.pages.currentWidget().horizontalScrollBar().maximum(), 0)
                self.assertTrue(box.isVisible())
                self.assertFalse(dialog.cloud_editor.isVisible())
                modal = []

                def dismiss():
                    child = app.activeModalWidget()
                    if child is not None:
                        modal.append(child.windowTitle())
                        child.reject()

                QTimer.singleShot(20, dismiss)
                dialog.open_profile()
                self.assertEqual(modal, ["Правила для приложений" if ui == "ru" else "Application rules"])
                dialog.select(6)
                dialog.select(3)
                self.assertEqual(box.currentData(), "lower")
                dialog.save()
                db.db.close()
                owner.store = db = storage.Store(folder)
                self.addCleanup(db.db.close)
                again = settings.Settings(owner, 3)
                self.assertEqual(again.controls["first_case"].currentData(), "lower")
                again.reject()
                db.db.close()
                owner.deleteLater()
                app.processEvents()
        audio.sd.InputStream.assert_not_called()

    def test_delivery(self):
        for mode, expected in (("lower", "hello API."), ("upper", "Hello API.")):
            for practice in (True, False):
                db = storage.Store(Path(lab.name)/(mode + str(practice)))
                self.addCleanup(db.db.close)
                db.save(dict(first_case=mode))
                s = pipeline.Session("hold", db.cfg, [], [])
                s.practice = practice
                if not practice:
                    s.target = native.Target((100, 101, 90), (42, 101, 4), "chrome")
                s.capture.stream = lambda: iter([np.zeros(1600, dtype="f")])
                s.capture.released = time.perf_counter()
                pipe = pipeline.Pipeline()
                self.addCleanup(pipe.worker.shutdown)
                pipe.speech = Mock(device="cpu")
                done = Mock()
                pipe.done.connect(done)
                with patch.object(pipe, "infer", return_value="Hello API."):
                    pipe.capture(s)
                done.assert_called_once()
                w = Mock(active=s, store=db, shutting=False, suspended=False, delivery_id=3,
                         last="prior", click=None, repeat_pending=False)
                w.deliver = Client.deliver.__get__(w)
                w._deliver = Client._deliver.__get__(w)
                w.check_window.return_value = True
                w.practice_ready.return_value = True
                w.practice_input.hasFocus.return_value = True
                with patch.object(native, "modifiers", return_value=False):
                    Client.done(w, *done.call_args.args)
                w.keys.remove.assert_called_once_with("cancel")
                if practice:
                    w.practice_input.insertPlainText.assert_called_once_with(expected)
                    self.assertEqual(w.last, "prior")
                    self.assertEqual(db.records(), [])
                    w.paste.insert.assert_not_called()
                else:
                    valid = w.paste.insert.call_args.kwargs["valid"]
                    w.paste.insert.assert_called_once_with(s.target, expected, valid=valid)
                    self.assertTrue(valid())
                    w.delivery_id += 1
                    self.assertFalse(valid())
                    self.assertEqual(w.last, expected)
                    record, = db.records()
                    self.assertEqual((record["raw"], record["text"]), ("Hello API.", expected))
        audio.sd.InputStream.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
