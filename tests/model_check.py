"""Verify the effective local model and preservation of the saved preference."""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget
from engine_host import effective
import models
import visual
from settings import Settings
from storage import Store

app = QApplication([])
app.setQuitOnLastWindowClosed(False)
for ui in ("en", "ru"):
    with tempfile.TemporaryDirectory() as folder, patch("audio.devices", return_value={}):
        owner = QWidget()
        owner.dark = ui == "ru"
        owner.keys = Mock()
        owner.clear_history = Mock()
        owner.store = Store(Path(folder))
        owner.store.save(dict(ui=ui, model="turbo", language="ru", setup_id="saved"))
        app.setStyleSheet(visual.theme(owner.dark))
        installed = {"tiny", "turbo", "small"}
        try:
            with patch("models.ready", side_effect=installed.__contains__), patch(
                "models.cuda_installed", return_value=False
            ), patch("models.download") as fetch:
                d = Settings(owner, 2)
                d.resize(780, 520)
                d.show()
                QTest.qWait(120)
                combo = d.controls["model"]
                assert combo.currentData() == effective(owner.store.cfg)["model"] == "turbo"
                assert "Turbo" in combo.currentText() and "CPU" in d.cpu_note.text()
                d.reject()
                installed.remove("turbo")
                d = Settings(owner, 2)
                d.show()
                QTest.qWait(120)
                combo = d.controls["model"]
                assert combo.currentData() == effective(owner.store.cfg)["model"] == "small"
                assert not hasattr(d, "presets")
                assert "Small" in combo.currentText() and "CPU" in d.cpu_note.text()
                assert "Turbo" in d.cpu_note.text()
                assert "Turbo" in d.descriptions["model"].text()
                d.folds[2].click()
                assert not d.removebtn.isEnabled() and d.cpu_note.isVisible()
                assert d.values()["model"] == "turbo"
                d.controls["gain"].setValue(114)
                d.savebtn.click()
                assert owner.store.cfg["model"] == "turbo"
                d = Settings(owner, 2)
                combo = d.controls["model"]
                device = d.controls["device"]
                device.setCurrentIndex(device.findData("cpu"))
                assert combo.currentData() == "turbo"
                device.setCurrentIndex(device.findData("auto"))
                assert combo.currentData() == "small"
                combo.setCurrentIndex(combo.findData("tiny"))
                assert d.values()["model"] == "tiny"
                d.reject()
                installed.remove("small")
                d = Settings(owner, 2)
                assert d.controls["model"].currentData() == "tiny"
                assert "Tiny" in d.cpu_note.text()
                d.reject()
                installed.add("small")
                d = Settings(owner, 2)
                combo = d.controls["model"]
                combo.activated.emit(combo.currentIndex())
                assert d.values()["model"] == "small"
                d.savebtn.click()
                assert owner.store.cfg["model"] == "small"
                assert owner.store.cfg["language"] == "ru" and owner.store.cfg["ui"] == ui
                assert owner.store.cfg["setup_id"] == "saved"
                fetch.assert_not_called()
            with patch("models.cuda_installed", return_value=True):
                owner.store.save(dict(model="turbo"))
                d = Settings(owner, 2)
                assert d.controls["model"].currentData() == "turbo" and d.cpu_note.isHidden()
                d.reject()
        finally:
            owner.store.db.close()
            owner.deleteLater()
        print(ui, "passed")
