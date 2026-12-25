"""Integration checks exclusive to a disposable Windows GitHub-hosted runner."""

import hashlib
import json
import os
import sys
import threading
from pathlib import Path

if not (
    os.environ.get("GITHUB_ACTIONS") == "true"
    and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
    and os.environ.get("GITHUB_REPOSITORY") == "corpsense/saygoose"
    and sys.platform == "win32"
    and __debug__
):
    raise SystemExit("Requires the disposable Windows release job")

import channel
import storage

base = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "FlowVoice"
assert channel.BASE == base
assert storage.ROOT == base.parents[1] / "FlowVoice"
candidate = Path(__file__).resolve().parents[1] / "app"
phase, scenario = sys.argv[1:]
assert scenario in ("clean","upgrade","upgrade300","upgrade302","upgrade303", "upgrade304")
baseline = {"upgrade300": "3.0.0", "upgrade302": "3.0.2", "upgrade303": "3.0.3", "upgrade304": "3.0.4"}.get(scenario, "2.10.0")
active = channel.active()
if active:
    sys.path.insert(0, str(active))
import native
import updates

assert updates.INSTALLED
for name in ("channel.py", "release.pub"):
    assert (base / name).read_bytes() == (candidate / name).read_bytes()
manifest = json.loads((candidate / "release.json").read_bytes())
channel.validate(manifest)
assert all(
    channel.matches(candidate / f, meta) for f, meta in manifest["files"].items()
)

db = storage.Store()
sample = dict(
    language="ru",
    ui="ru",
    theme="dark",
    model="turbo",
    startup=True,
    updates=False,
    hold="Ctrl+Alt",
    toggle="F9",
)
if scenario in ("upgrade302", "upgrade303", "upgrade304"):
    # The selector added in 3.0.2 must survive apply, rollback and reinstall.
    sample["first_case"] = "lower"
weights = storage.MODELS / "turbo" / "model.bin"
saved = Path(os.environ["RUNNER_TEMP"]) / "model-check.json"
with weights.open("rb") as file:
    identity = [
        weights.stat().st_mtime_ns,
        hashlib.file_digest(file, "sha256").hexdigest(),
    ]

if phase in ("first", "old"):
    assert db.cfg["ui"] == "en" and db.cfg["model"] == "turbo" and not db.records()
    assert active is None
    saved.write_text(json.dumps(identity))
    db.save(sample)
    db.add("test", "Test text", 2, "Whisper", 0.1)
    db.put("dict", [{"phrase": "test", "value": "Test"}])
    db.put("snippet", [{"phrase": "closing", "value": "Kind regards"}])
    native.autostart(True)

assert json.loads(saved.read_text()) == identity
assert all(db.cfg[key] == value for key, value in sample.items())
assert db.records()[0]["text"] == "Test text"
assert db.terms("dict")[0]["value"] == "Test"
assert db.terms("snippet")[0]["value"] == "Kind regards"
db.db.close()
if phase == "old":
    assert updates.VERSION == baseline
    new = updates.latest(str(candidate))
    assert new == manifest and new["version"] == "3.0.5"
    folder = updates.stage(str(candidate), new, threading.Event())
    channel.activate(folder, new)
    assert channel.active() == folder
elif phase == "rollback":
    assert updates.VERSION == "3.0.5" and updates.rollback_version() == baseline
    updates.rollback(baseline)
    assert channel.active() is None
elif phase == "restored":
    assert updates.VERSION == baseline and active is None
elif phase in ("first", "over"):
    assert updates.VERSION == "3.0.5" and active is None
    assert all(channel.matches(base / f, meta) for f, meta in manifest["files"].items())
    assert json.loads((base / "flow.original").read_bytes()) == manifest
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from main import Flow
    from types import SimpleNamespace
    from time import perf_counter

    sys.argv.append("--tray")
    app = QApplication([])
    db = storage.Store()
    win = Flow(db)
    try:
        assert win.windowTitle() == "SayGoose" and not win.isVisible()
        assert win.tray.isVisible() and not win.tray.icon().isNull()
        assert all(k in win.keys.registered for k in ("hold", "repeat", "toggle"))
        src = SimpleNamespace(
            first=True, meter_at=perf_counter(), meter=0.025, painted=None
        )
        win.overlay.display("listening", db.cfg, capture=src)
        QTest.qWait(120)
        assert win.overlay.isVisible() and win.overlay.width() == 154
        assert win.overlay.show_goose and src.painted
        win.overlay.animate(0)
        QTest.qWait(250)
        assert not win.overlay.clock.isActive()
    finally:
        win.shutdown()
        win.pipe.worker.shutdown(wait=True)
        db.db.close()
else:
    raise ValueError(phase)
print(
    "PASS",
    phase,
    updates.VERSION,
    "signed files, profile, history, terms and cached model",
)
