"""Offscreen Qt, synthetic SQLite and simulated key edges. Run in a fresh process."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
src = ROOT / "app"
sys.path.insert(0, str(src))
lab = tempfile.TemporaryDirectory()
for name in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "HOME", "USERPROFILE", "HF_HOME"):
    os.environ[name] = lab.name
os.environ.update(QT_QPA_PLATFORM="offscreen", HF_HUB_OFFLINE="1")
os.environ.pop("SAYGOOSE_HOME", None)
# The installed build has a separate legacy override. Start with a clean environment.
for name in tuple(os.environ):
    if name.endswith("_HOME") and name != "HF_HOME":
        os.environ.pop(name)
sys.modules["sounddevice"] = Mock()
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QSystemTrayIcon, QScrollArea
import audio, channel, cloud, hub, main, models, native, pipeline, storage, updates
import numpy as np

assert storage.ROOT.parent == Path(lab.name)
assert all(Path(m.__file__).parent == src for m in (main, hub, storage, channel, updates))
Client = next(c for c in vars(main).values() if isinstance(c, type) and hub.Hub in c.__bases__)
app = QApplication([])
app.setQuitOnLastWindowClosed(False)
audio.sd.default.device = (0, 0)
audio.sd.InputStream.side_effect = AssertionError("Unexpected capture")


class Practice(unittest.TestCase):
    def setUp(self):
        for obj, name, value in (
            (audio, "devices", {"USB": 0}), (hub, "panel_is_light", True),
            (QSystemTrayIcon, "show", None), (Client, "warm", None),
            (Client, "warm_if_needed", None), (models, "ready", True),
            (pipeline.Pipeline, "start", None), (native, "Hotkeys", Mock()),
        ):
            self.enterContext(patch.object(obj, name, return_value=value))
        self.guards = [self.enterContext(patch.object(obj, method, side_effect=AssertionError(method)))
                       for obj, method in ((native, "focus"), (native, "target"), (native, "FieldClick"),
                                           (native.Paste, "insert"), (Client, "deliver"),
                                           (cloud, "key"), (cloud, "set_key"), (models, "download"),
                                           (native, "autostart"), (audio, "wav"),
                                           (pipeline, "pcm16"), (pipeline, "wav_blocks"))]
        tmp = self.enterContext(tempfile.TemporaryDirectory(dir=lab.name))
        self.db = storage.Store(Path(tmp))
        self.addCleanup(self.db.db.close)
        self.db.save(dict(ui=self.lang, history=True, audio=True, updates=False, duck=False,
                          mic="USB", theme="dark" if self.lang == "ru" else "light"))
        if self._testMethodName == "test_busy_cancel":
            native.Hotkeys.return_value.bind.side_effect = ValueError("Busy · Esc")
        self.w = w = Client(self.db)
        self.addCleanup(self.close_window)
        w.overlay.display = Mock()
        w.overlay.animate = Mock()
        w.show()
        app.processEvents()
        self.guards.append(self.enterContext(patch.object(self.db, "add", side_effect=AssertionError)))
        self.last = w.last = "prior"

    def close_window(self):
        w = self.w
        if w.practice:
            w.practice.close()
        w.shutdown()
        w.pipe.worker.shutdown(wait=True)
        w.deleteLater()
        app.processEvents()

    def tearDown(self):
        self.assertEqual(self.db.records(), [])
        self.assertEqual(self.w.last, self.last)
        self.assertTrue(self.db.cfg["history"] and self.db.cfg["audio"])
        for guard in self.guards:
            guard.assert_not_called()
        audio.sd.InputStream.assert_not_called()

    def open(self):
        w = self.w
        w.practice_window()
        w.practice.activateWindow()
        QTest.qWait(20)
        self.assertTrue(w.practice_input.hasFocus())
        return w

    def start(self, action="hold"):
        w = self.w
        w.hotkey(action)
        s = w.active
        self.assertTrue(s and s.practice)
        for cfg in (s.cfg, s.capture.cfg):
            self.assertFalse(cfg["audio"] or cfg["history"])
        self.assertTrue(w.practice_input.hasFocus())
        s.stamp("capture")
        return s

    def late(self, s):
        w = self.w
        self.assertTrue(s.capture.cancel.is_set())
        status = w.practice_metrics.text() if w.practice else None
        w.preview(s, "stale")
        w.done(s, dict(text="stale", fallback=False))
        w.failed(s, "mic:late")
        w.slow_practice(s)
        if w.practice:
            self.assertEqual(w.practice_metrics.text(), status)
            self.assertEqual(w.practice_input.toPlainText(), "")

    def test_tab_buttons_and_archive(self):
        w = self.open()
        buttons = w.practice.findChildren(QPushButton)
        self.assertEqual(len(buttons), 3)
        for button in buttons:
            button.setFocus()
            s = self.start()
            w.hotkey("release")
            # Exercise the real pipeline's archive and completion paths without a device.
            s.capture.stream = lambda: iter([np.zeros(1600, dtype="f")])
            with patch.object(w.pipe, "infer", return_value="sample"), \
                 patch.object(pipeline, "process", return_value=("sample", False)):
                w.pipe.capture(s)
            self.assertIsNone(w.active)
            self.assertEqual(w.practice_input.toPlainText(), "sample")
            w.clear_practice()
        QTest.keyClick(w.practice_input, Qt.Key_Tab)
        self.assertIsInstance(app.focusWidget(), QPushButton)
        s = self.start("toggle")
        w.hotkey("toggle")
        QTest.keyClick(w.practice_input, Qt.Key_Tab)
        w.done(s, dict(text="discard", fallback=False))
        self.assertEqual(w.practice_input.toPlainText(), "")
        self.assertIn(w.t("Фокус изменился", "Focus changed"), w.practice_metrics.text())
        w.hotkey("repeat")

    def test_suspend_clear_and_retry(self):
        w = self.open()
        s = self.start()
        w.preview(s, "temporary")
        w.power_changed(True)
        self.assertTrue(w.suspended)
        self.assertIsNone(w.active)
        self.assertEqual(w.practice_metrics.text(), w.practice_notice())
        self.late(s)
        w.power_changed(False)
        w.practice.activateWindow()
        QTest.qWait(20)
        s = self.start()
        w.hotkey("release")
        self.button(w.practice, w.t("Очистить", "Clear")).click()
        self.late(s)
        s = self.start()
        w.hotkey("release")
        w.done(s, dict(text="fresh", fallback=False))
        self.assertEqual(w.practice_input.toPlainText(), "fresh")
        w.hotkey("repeat")

    def test_clear_minimize_close_and_escape(self):
        w = self.w
        for action in ("clear", "minimize", "close", "escape", "cancel"):
            for processing in (False, True):
                self.open()
                s = self.start()
                if processing:
                    w.hotkey("release")
                    w.slow_practice(s)
                    self.assertIn(w.t("Распознавание", "Still transcribing"), w.practice_metrics.text())
                if action == "clear":
                    w.practice_input.setPlainText("fixture")
                    self.button(w.practice, w.t("Очистить", "Clear")).click()
                    self.assertTrue(w.practice_input.hasFocus())
                elif action == "minimize":
                    w.practice.showMinimized()
                    app.processEvents()
                    w.hotkey("hold")
                    w.hotkey("repeat")
                    w.practice.showNormal()
                elif action == "close":
                    w.practice.close()
                elif action == "escape":
                    QTest.keyClick(w.practice_input, Qt.Key_Escape)
                else:
                    w.hotkey("cancel")
                self.assertIsNone(w.active, action)
                if w.practice:
                    w.practice.close()
                self.open()
                new = self.start()
                self.late(s)
                self.assertIs(w.active, new)
                w.hotkey("cancel")
                w.practice.close()

    def test_inactive_and_repeat(self):
        w = self.open()
        s = self.start()
        w.activateWindow()
        QTest.qWait(25)
        self.assertFalse(w.practice.isActiveWindow())
        w.hotkey("release")
        w.done(s, dict(text="discard", fallback=False))
        self.assertEqual(w.practice_input.toPlainText(), "")
        for key in ("hold", "toggle", "pair_down", "repeat"):
            w.hotkey(key)
            self.assertIsNone(w.active)
        w.practice.close()
        w.hotkey("hold")
        self.assertFalse(w.active.practice)
        self.assertTrue(w.active.cfg["history"] and w.active.cfg["audio"])
        w.practice_window()
        self.assertIsNone(w.practice)
        w.abort()

    def test_double_tap_and_errors(self):
        w = self.open()
        first = self.start("pair_down")
        w.hotkey("pair_up")
        self.assertTrue(first.capture.cancel.is_set())
        s = self.start("pair_down")
        self.assertEqual(s.mode, "toggle")
        w.hotkey("pair_up")
        w.hotkey("pair_down")
        self.assertTrue(s.capture.stop.is_set())
        w.failed(s, "mic:OSError")
        self.assertIn("Windows", w.practice_metrics.text())
        w.store.save(dict(engine="openai", local=False))
        self.assertIn(w.t("облачная", "Cloud"), w.practice_notice())

    def button(self, obj, title):
        app.processEvents()
        matches = [b for b in obj.findChildren(QPushButton) if b.isVisible() and b.text() == title]
        self.assertEqual(len(matches), 1, title)
        return matches[0]

    def test_home(self):
        w = self.w
        title = w.t("Пробная диктовка", "Try dictating")
        for width, height in ((940, 600), (1138, 750), (1440, 900)):
            w.resize(width, height)
            QTest.qWait(40)
            self.assertTrue(all(not a.horizontalScrollBar().maximum()
                                for a in w.findChildren(QScrollArea) if a.isVisible()))
        self.assertTrue(any(x.isVisible() and x.text() == w.t("Добро пожаловать в SayGoose",
                            "Welcome to SayGoose") for x in w.findChildren(QLabel)))
        self.button(w, title).click()
        self.assertIn("Ctrl+Win", w.practice_hint.text())
        self.assertIn("Esc", w.practice_hint.text())
        w.practice.close()
        with patch.object(w, "settings") as settings:
            with patch.object(models, "ready", return_value=False):
                w.navigate(0)
                self.button(w, w.t("Выбрать модель", "Choose model")).click()
                settings.assert_called_once_with(2)
            w.store.save(dict(hold="", toggle=""))
            w.navigate(0)
            self.button(w, w.t("Настроить клавиши", "Edit shortcuts")).click()
            settings.assert_called_with(4)
        for hold, toggle in (("", "F14"), ("F15", "")):
            w.store.save(dict(hold=hold, toggle=toggle, cancel="F16"))
            w.navigate(0)
            self.button(w, title).click()
            self.assertIn(hold or toggle, w.practice_hint.text())
            self.assertIn("F16", w.practice_hint.text())
            w.practice.close()

    def test_busy_cancel(self):
        w = self.w
        w.keys.bind.assert_called_once_with(self.db.cfg, check_cancel=True)
        self.assertIn("Busy", w.shortcut_error)
        with patch.object(w, "settings") as settings:
            w.practice_window()
            settings.assert_called_once_with(4)

    def test_rollback_dialog(self):
        w, dialog = self.w, Mock()
        with patch.object(main.QMessageBox, "question", return_value=main.QMessageBox.No) as ask, \
             patch.object(w, "shutdown") as shutdown, patch.object(updates, "rollback") as rollback:
            w.restore_previous(dialog, "3.0.0")
            rollback.assert_not_called()
            ask.return_value = main.QMessageBox.Yes
            rollback.side_effect = ValueError
            w.restore_previous(dialog, "3.0.0")
            self.assertTrue(w.store.cfg["auto_apply"])
            shutdown.assert_not_called()
            rollback.side_effect = None
            w.pending_update = Mock()
            w.restore_previous(dialog, "3.0.0")
            self.assertFalse(w.store.cfg["auto_apply"])
            self.assertTrue(w.cancel_update.is_set())
            self.assertIsNone(w.pending_update)
            dialog.reject.assert_called_once()
            shutdown.assert_called_once()



if __name__ == "__main__":
    assert __debug__ and updates.VERSION == "3.0.4"
    suite = unittest.TestSuite()
    for lang in ("en", "ru"):
        cls = type("Practice_" + lang, (Practice,), dict(lang=lang))
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    lab.cleanup()
    sys.exit(not result.wasSuccessful())
