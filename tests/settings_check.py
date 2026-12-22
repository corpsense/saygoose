"""Regression checks for the local settings design. Temporary SQLite profiles only."""

import os
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import visual
from settings import Settings
from storage import Store

app = QApplication([])
app.setQuitOnLastWindowClosed(False)


def verify(folder, ui):
    w = QWidget()
    w.dark = ui == "ru"
    app.setStyleSheet(visual.theme(w.dark))
    w.keys, w.clear_history = Mock(), Mock()
    db = w.store = Store(folder)
    try:
        db.save(
            dict(ui=ui, hold="Ctrl+Alt", model="turbo", prompt="  original  ", setup_id="saved")
        )
        db.add("Fixture", "Fixture", 1, "test", 1, b"")
        d = Settings(w)
        d.resize(780, 520)
        d.show()
        QTest.qWait(30)
        assert not d.rows["baseline"].isVisible(), "Advanced typing estimate exposed on General"
        assert d.rows["startup"].isVisible() and d.rows["ui"].isVisible()
        d.tabs[0].setFocus()
        QTest.keyClick(d.tabs[0], Qt.Key_Tab)
        assert d.controls["ui"].hasFocus(), "Tab should enter current section"
        d.tabs[0].setFocus()
        QTest.keyClick(d.tabs[0], Qt.Key_Down)
        assert d.pages.currentIndex() == 4 and d.controls["hold"].isVisible()
        d.select(1)
        assert d.test_button.isVisible() and not d.rows["vad"].isVisible()
        with patch("audio.Capture", side_effect=AssertionError("unavailable device")) as capture:
            with patch("audio.refresh_devices", return_value={"Test · API": 2}):
                d.refresh_inputs()
            mic = d.controls["mic"]
            mic.setCurrentIndex(mic.findData("Test · API"))
            assert d.test_button.isEnabled() and not d.device_note.text()
            from audio import _Inputs
            for name in ("Test · API", "Different · API"):
                only_duplicates = _Inputs()
                only_duplicates.ambiguous = True
                only_duplicates.duplicates = frozenset([name])
                with patch("audio.refresh_devices", return_value=only_duplicates):
                    d.refresh_inputs()
                assert not d.test_button.isEnabled(), "Test must not invite a click on a missing device"
                desc = d.device_note.text()
                assert d.test_button.toolTip() and d.test_button.accessibleDescription() == desc
                duplicate = "одинаков" if ui == "ru" else "duplicate"
                assert (duplicate in desc) == (name == "Test · API"), desc
                d.test_button.click()
                assert not d.check and not capture.called
            with patch("audio.refresh_devices", return_value={"Test · API": 4}):
                d.refresh_inputs()
            assert mic.currentData() == "Test · API"
            assert d.test_button.isEnabled() and not d.test_button.toolTip()
            mic.setCurrentIndex(mic.findData(""))
        d.folds[1].click()
        assert d.rows["vad"].isVisible()
        d.controls["duck"].click()
        assert not d.rows["reduction"].isVisible()
        d.select(2)
        assert d.rows["language"].isVisible() and d.rows["model"].isVisible()
        assert all(
            not d.rows[k].isVisible() for k in ("engine", "cloud_model", "profile", "device")
        )
        d.folds[2].click()
        assert d.rows["device"].isVisible()
        d.controls["language"].setCurrentIndex(1)
        assert not d.rows["mixed"].isVisible()
        d.select(3)
        assert not d.controls["prompt"].isVisible()
        assert d.context_link.isVisible()
        d.context_link.click()
        assert d.pages.currentIndex() == 6 and d.controls["context"].hasFocus()
        d.controls["context"].click()
        d.select(3)
        assert not d.context_link.isVisible() and d.profiles.isVisible()
        d.controls["edit"].setCurrentIndex(0)
        assert not d.rows["style"].isVisible()
        d.select(6)
        assert not d.secret.isVisible()
        d.controls["history"].click()
        assert not d.rows["days"].isVisible() and not d.rows["audio"].isVisible()
        d.controls["local"].click()
        d.select(2)
        assert d.rows["engine"].isVisible()
        d.controls["engine"].setCurrentIndex(1)
        assert d.rows["cloud_model"].isVisible() and not d.rows["model"].isVisible()
        d.select(3)
        d.controls["edit"].setCurrentIndex(2)
        assert d.controls["prompt"].isVisible()
        d.select(6)
        d.controls["local"].click()
        assert d.values()["engine"] == "local" and d.values()["edit"] == "rules"
        d.select(7)
        assert d.check_update.isVisible() and not d.rows["update_source"].isVisible()
        QTest.keyClick(d, Qt.Key_Escape)
        assert not d.isVisible() and db.cfg["history"] and db.cfg["duck"]
        d = Settings(w, 5)
        d.show()
        assert d.preview.isVisible()
        d.controls["size"].setValue(120)
        d.controls["position"].setCurrentIndex(1)
        d.controls["sounds"].click()
        QTest.qWait(40)
        QTest.keyClick(d, Qt.Key_S, Qt.ControlModifier)
        assert d.result() == 1
        db.db.close()
        db = w.store = Store(folder)
        assert db.cfg["position"] == "left" and db.cfg["size"] == 120 and db.cfg["sounds"]
        assert db.cfg["prompt"] == "  original  "
        assert db.cfg["model"] == "turbo" and db.cfg["hold"] == "Ctrl+Alt"
        assert db.cfg["setup_id"] == "saved" and db.records()[0]["text"] == "Fixture"
        print(ui, "visibility, navigation, cancel, save and reopen OK")
    finally:
        db.db.close()


with tempfile.TemporaryDirectory() as tmp, patch("audio.devices", return_value={}):
    for ui in ("en", "ru"):
        verify(Path(tmp) / ui, ui)
