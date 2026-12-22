"""Isolated Windows tests. No real keystrokes, accounts, microphone, volume or clipboard."""
import ctypes
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

src = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(src))
lab = tempfile.TemporaryDirectory()
for key in list(os.environ):
    if key.endswith("_HOME"):
        os.environ.pop(key)
for key in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "HOME", "USERPROFILE", "HF_HOME"):
    os.environ[key] = lab.name
os.environ.update(QT_QPA_PLATFORM="offscreen", HF_HUB_OFFLINE="1")
sys.modules["sounddevice"] = Mock()

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QSystemTrayIcon
import audio, cloud, hub, main, models, native, pipeline, storage

assert storage.ROOT.parent == Path(lab.name)
assert Path(main.__file__).parent == src and Path(native.__file__).parent == src
app = QApplication([])
app.setQuitOnLastWindowClosed(False)
audio.sd.default.device = (0, 0)
audio.sd.InputStream.side_effect = AssertionError("Unexpected capture")
FIELD = native.Target((100, 103, 90), (42, 103, 5), "chrome")
OTHER = native.Target(FIELD.identity, (42, 103, 6), "chrome")


RealHotkeys = native.Hotkeys
real_shortcut = native.shortcut


class Controller(unittest.TestCase):
    def setUp(self):
        for obj, name, value in (
            (audio, "devices", {"USB": 0}), (hub, "panel_is_light", True),
            (QSystemTrayIcon, "show", None), (main.Flow, "warm", None),
            (main.Flow, "warm_if_needed", None), (models, "ready", True),
            (pipeline.Pipeline, "start", None), (native, "Hotkeys", Mock()),
            (native, "modifiers", False), (native, "FieldClick", Mock()),
            (native, "focus", FIELD.identity),
        ):
            self.enterContext(patch.object(obj, name, return_value=value))
        self.guards = [self.enterContext(patch.object(obj, method, side_effect=AssertionError(method)))
                       for obj, method in ((native, "autostart"), (native, "shortcut"),
                                           (cloud, "key"), (cloud, "set_key"), (models, "download"))]
        self.send = self.enterContext(patch.object(native.u, "SendInput", side_effect=AssertionError))
        self.enterContext(patch.object(native, "QGuiApplication", Mock()))
        folder = self.enterContext(tempfile.TemporaryDirectory(dir=lab.name))
        self.db = storage.Store(Path(folder))
        self.addCleanup(self.db.db.close)
        self.db.save(dict(history=True, audio=True, ui="en", updates=False, duck=False, mic="USB"))
        self.w = main.Flow(self.db)
        self.addCleanup(self.close_window)
        self.w.overlay.display = Mock()
        self.w.overlay.animate = Mock()
        self.w.notify = Mock()

    def close_window(self):
        self.w.shutdown()
        self.w.pipe.worker.shutdown(wait=True)
        self.w.deleteLater()
        app.processEvents()

    def tearDown(self):
        for guard in self.guards:
            guard.assert_not_called()
        audio.sd.InputStream.assert_not_called()

    @staticmethod
    def result():
        return dict(text="Sample", raw="sample", engine="Synthetic", duration=1, audio=b"sample", fallback=False)

    def test_auto_recovery_clears_failed_status_for_correct_model_only(self):
        for state in ("recovered", "newer", "other"):
            self.w.hotkey("hold")
            session = self.w.active
            current = self.w.warming_cfg = self.w.dictation_cfg()
            self.w.warmed(current, "Model error · FileNotFoundError")
            before = self.w.status
            self.assertNotIn("CPU", before)
            session.target = FIELD
            session.capture.finish()
            host = self.w.pipe.speech
            cfg = pipeline.effective(session.cfg)
            loaded = (cfg["engine"], cfg["model"], cfg["device"], cfg["review"])
            if state == "newer":
                self.w.warming_cfg = self.w.dictation_cfg()
            if state == "other":
                loaded = ("local", "other", cfg["device"], cfg["review"])
            with (
                patch.object(host, "loaded", loaded),
                patch.object(host, "device", "CPU"),
                patch.object(host, "process", Mock(poll=Mock(return_value=None))),
                patch.object(native, "target", return_value=FIELD),
                patch.object(self.w.paste, "insert", return_value=True),
            ):
                self.w.done(session, self.result())
            if state == "recovered":
                self.assertIn("CPU", self.w.engine_label.text())
                self.assertIn(models.label(cfg["model"]), self.w.status)
            else:
                self.assertEqual(self.w.status, before)
            self.w.warming_cfg = None

    def test_processing_failure_during_long_capture_is_not_a_device_fault(self):
        for language in ("ru", "en"):
            self.db.save({"ui": language})
            self.w.hotkey("hold")
            s = self.w.active
            s.capture.stream = lambda: iter([np.full(22 * audio.RATE, .01, dtype="f")])
            with patch.object(self.w.pipe.worker, "submit", side_effect=RuntimeError("test-only")):
                self.w.pipe.capture(s)
            self.assertIsNone(self.w.active)
            self.assertTrue(s.capture.cancel.is_set())
            status, _, text = self.w.overlay.display.call_args.args
            self.assertEqual(status, "error")
            self.assertIn("повторите" if language == "ru" else "try again", text.lower())
            self.assertNotIn("test-only", text)
            self.assertEqual(self.db.records(), [])

    def test_driver_timeout_before_frames_and_on_close_aborts_without_delivery(self):
        for phase in ("opening", "closing"):
            with self.subTest(phase=phase), patch.object(
                self.w, "DEVICE_TIMEOUT_MS", 60, create=True
            ), patch.object(native, "target", return_value=FIELD), patch.object(
                self.w.paste, "insert"
            ) as sent:
                self.w.hotkey("toggle")
                session = self.w.active
                self.assertIsNotNone(session)
                if phase == "closing":
                    session.stamp("capture")
                    self.w.hotkey("toggle")
                QTest.qWait(145)
                self.assertIsNone(self.w.active)
                self.assertTrue(session.capture.cancel.is_set())
                self.assertFalse(self.w.focus_guard.isActive())
                self.assertIsNone(self.w.click)
                self.assertEqual(self.w.overlay.display.call_args.args[0], "unavailable")
                self.assertIn("microphone", self.w.overlay.display.call_args.args[-1].lower())
                self.w.done(session, self.result())
                self.assertFalse(self.w.last)
                self.assertFalse(self.db.records())
                sent.assert_not_called()

    def test_driver_guard_is_not_a_dictation_or_decoder_time_limit(self):
        with patch.object(self.w, "DEVICE_TIMEOUT_MS", 60, create=True), patch.object(
            native, "target", return_value=FIELD
        ), patch.object(self.w.paste, "insert", return_value=True) as sent:
            self.w.hotkey("hold")
            session = self.w.active
            session.capture.first = session.capture.meter_at = main.time.perf_counter()
            session.stamp("capture", session.capture.first)
            QTest.qWait(145)
            self.assertIs(self.w.active, session)
            self.w.hotkey("release")
            session.stamp("closed")
            QTest.qWait(145)
            self.assertIs(self.w.active, session)
            self.assertFalse(session.capture.cancel.is_set())
            self.w.done(session, self.result())
            sent.assert_called_once()
            self.assertEqual(len(self.db.records()), 1)
            self.assertFalse(self.w.device_guard.isActive())

    def test_driver_timer_cannot_cross_cancel_and_new_session(self):
        with patch.object(self.w, "DEVICE_TIMEOUT_MS", 60, create=True):
            self.w.hotkey("hold")
            old = self.w.active
            self.w.hotkey("cancel")
            self.assertFalse(self.w.device_guard.isActive())
        self.w.hotkey("toggle")
        current = self.w.active
        self.assertIsNot(old, current)
        QTest.qWait(145)
        self.w.failed(old, "mic:DeviceTimeout")
        self.assertIs(self.w.active, current)
        self.w.hotkey("cancel")
        self.assertFalse(self.w.device_guard.isActive())
        self.assertFalse(self.db.records())

    def test_skipped_draft_does_not_discard_real_utterance(self):
        pipe = pipeline.Pipeline()
        self.addCleanup(pipe.worker.shutdown)
        s = pipeline.Session("hold", dict(self.db.cfg, engine="local", edit="off"), [], [])
        s.practice = True
        pipe.speech.device = "CUDA"
        s.capture.stream = lambda: iter([np.full(3200, .03, dtype="f")] * 8)
        done, failed = [], []
        pipe.done.connect(lambda _, data: done.append(data))
        pipe.failed.connect(lambda _, msg: failed.append(msg))
        real = pipe.enqueue

        def submit(session, samples, *, partial=False):
            if partial:
                raise RuntimeError("no draft worker")
            return real(session, samples)

        with patch.object(pipe, "enqueue", side_effect=submit) as calls, patch.object(
            pipe.speech, "recognize", return_value="Text"
        ):
            pipe.capture(s)
        self.assertFalse(failed)
        self.assertEqual([x["raw"] for x in done], ["Text"])
        self.assertEqual(calls.call_count, 2)

    def test_long_optional_archive_is_blockwise_and_byte_exact(self):
        # Deliberately non-aligned frames cross two ASR boundaries.
        x = (1.2 * np.sin(np.arange(audio.RATE * 45 + 61, dtype="f") / 7.3)).astype("f")
        expected = audio.wav(x)
        pipe = pipeline.Pipeline()
        self.addCleanup(pipe.worker.shutdown)
        s = pipeline.Session("hold", dict(self.db.cfg, engine="local", edit="off"), [], [])
        s.capture.stream = lambda: iter(x[i:i + 343] for i in range(0, len(x), 343))
        done = []
        pipe.done.connect(lambda _, data: done.append(data))
        lengths, real = [], np.concatenate

        def bounded(*args, **kwargs):
            result = real(*args, **kwargs)
            lengths.append(len(result))
            return result

        with patch.object(np, "concatenate", side_effect=bounded), patch.object(
            pipe.speech, "recognize", return_value="Text"
        ) as asr:
            pipe.capture(s)
        self.assertEqual(len(done), 1)
        self.assertEqual(done[0]["audio"], expected)
        self.assertEqual(asr.call_count, 3)
        self.assertEqual(len(x), sum(len(x.args[0]) for x in asr.call_args_list))
        self.assertLessEqual(max(lengths), 22 * audio.RATE + 343)

    def test_release_near_split_keeps_context_and_archived_samples(self):
        # The last 100 ms are quieter than the rest of the window. Cutting
        # through them leaves too little audio for an independent decode.
        boundary = 22 * audio.RATE
        for extra, frame, lengths in (
            (0, 320, [boundary]),
            (640, 320, [boundary + 640]),
            (1247, 343, [boundary + 1247]),
            (audio.RATE, 320, [boundary - 800, audio.RATE + 800]),
            (audio.RATE, 343, [boundary - 800, audio.RATE + 800]),
        ):
            with self.subTest(extra=extra, frame=frame):
                x = np.full(boundary + extra, .29, dtype="f")
                x[boundary - 1600:boundary] = .002
                x[boundary:] = .38
                pipe = pipeline.Pipeline()
                self.addCleanup(pipe.worker.shutdown)
                s = pipeline.Session("hold", dict(self.db.cfg, engine="local", edit="off"), [], [])
                s.capture.stream = lambda: iter(x[i:i + frame] for i in range(0, len(x), frame))
                done = []
                pipe.done.connect(lambda _, data: done.append(data))
                with patch.object(pipe.speech, "recognize", return_value="Text") as asr:
                    pipe.capture(s)
                blocks = [call.args[0] for call in asr.call_args_list]
                self.assertEqual(list(map(len, blocks)), lengths)
                self.assertTrue(np.array_equal(np.concatenate(blocks), x))
                self.assertEqual([result["audio"] for result in done], [audio.wav(x)])

    def test_never_encode_archives_for_practice_or_private(self):
        for practice, private, history, audio_on in (
            (True, False, True, True), (False, True, True, True),
            (False, False, False, True), (False, False, True, False)
        ):
            with self.subTest(practice=practice, private=private, history=history, audio=audio_on):
                cfg = dict(self.db.cfg, engine="local", edit="off", private=private, history=history, audio=audio_on)
                pipe = pipeline.Pipeline()
                self.addCleanup(pipe.worker.shutdown)
                s = pipeline.Session("hold", cfg, [], [])
                s.practice = practice
                s.capture.stream = lambda: iter((np.ones(audio.RATE, dtype="f"),))
                done = []
                pipe.done.connect(lambda _, data: done.append(data))
                with patch.object(pipe.speech, "recognize", return_value="Text"):
                    pipe.capture(s)
                self.assertEqual(len(done), 1)
                self.assertTrue(done[0]["audio"] is None)

    def test_completed_call_cannot_cross_new_session(self):
        for event in ("cancel", "suspend", "replace"):
            self.w.hotkey("hold")
            session = self.w.active
            session.capture.finish()
            session.target = FIELD
            def during_probe(*args, **kwargs):
                if event == "suspend":
                    self.w.power_changed(True)
                else:
                    self.w.hotkey("cancel")
                    if event == "replace":
                        self.w.hotkey("hold")
                return FIELD

            with patch.object(native, "target", side_effect=during_probe), patch.object(
                    self.w.paste, "insert") as sent:
                self.w.done(session, self.result())
                sent.assert_not_called()
            self.assertTrue(session.capture.cancel.is_set())
            self.assertEqual(self.db.records(), [])
            self.assertFalse(self.w.last)
            if event == "replace":
                self.assertIsNotNone(self.w.active)
                self.assertIsNot(self.w.active, session)
                self.w.hotkey("cancel")
            if event == "suspend":
                self.w.power_changed(False)

    def test_close_without_tray_preserves_active_hold_and_waiting_text(self):
        from PySide6.QtGui import QCloseEvent
        self.db.save(dict(history=False, background=True))
        self.w.show()
        with patch.object(QSystemTrayIcon, "isSystemTrayAvailable", return_value=False):
            self.w.hotkey("hold")
            s = self.w.active
            for active in (True, False):
                if not active:
                    s.capture.finish()
                    self.w.done(s, self.result())
                    self.assertTrue(self.w.click)
                event = QCloseEvent()
                self.w.closeEvent(event)
                self.assertFalse(self.w.shutting)
                self.assertFalse(event.isAccepted())
                self.assertTrue(self.w.isVisible())
                if active:
                    self.assertIs(self.w.active, s)
                    self.assertFalse(s.capture.stop.is_set())
                else:
                    self.assertEqual(self.w.last, "Sample")
                    self.assertFalse(self.db.records())

    def test_suspend_releases_settings_meter_and_shutdown_cancels_download(self):
        with patch.object(cloud, "key", return_value=""):
            dialog = hub.Settings(self.w, 1)
        self.addCleanup(dialog.deleteLater)
        sample = dialog.check = audio.Capture(self.db.cfg)
        self.w.power_changed(True)
        self.assertTrue(sample.cancel.is_set())
        self.assertFalse(dialog.stop.is_set())
        self.w.power_changed(False)
        other = dialog.check = audio.Capture(self.db.cfg)
        self.w.shutdown()
        self.assertTrue(other.cancel.is_set())
        self.assertTrue(dialog.stop.is_set())

    def test_no_late_inference_after_worker_creation_fails(self):
        pipe = self.w.pipe
        session = pipeline.Session("hold", self.db.cfg, [], [])
        with patch.object(pipe, "infer") as infer:
            with patch.object(threading.Thread, "start", side_effect=RuntimeError("busy")):
                with self.assertRaises(RuntimeError):
                    pipe.enqueue(session, np.ones(3200, dtype="f"))
            pipe.worker.submit(lambda: None).result(3)
            infer.assert_not_called()

    def test_worker_stream_unavailable_at_exit(self):
        self.w.hotkey("hold")
        s = self.w.active
        with patch.object(threading.Thread, "start", side_effect=RuntimeError("busy")), patch.object(
                main.QApplication, "quit") as quit:
            self.w.shutdown()
        quit.assert_called_once()
        self.assertTrue(s.capture.cancel.is_set())

    def test_update_thread_failure_leaves_retry_available(self):
        source = self.db.cfg["update_source"]
        self.w.show_offer = Mock()
        self.w.offer = {"format": 1}
        self.db.cfg["updates"] = True
        with patch.object(threading.Thread, "start", side_effect=RuntimeError("busy")):
            self.w.check_release(source)
            self.assertFalse(self.w.updating)
            self.w.stage_release(source, self.w.offer, self.w.cancel_update)
            self.assertFalse(self.w.updating)
            self.assertEqual(self.w.show_offer.call_args.args[-1], "error")
        self.db.cfg["updates"] = False

    def test_settings_background_task_can_be_retried(self):
        with patch.object(cloud, "key", return_value=""):
            dlg = hub.Settings(self.w, 2)
        self.addCleanup(dlg.deleteLater)
        with patch.object(threading.Thread, "start", side_effect=RuntimeError("busy")):
            dlg.measure_pc()
            self.assertFalse(dlg.measuring)
            self.assertTrue(dlg.advice_button.isEnabled())
            dlg.load()
            self.assertFalse(dlg.jobs)
            self.assertTrue(dlg.savebtn.isEnabled())
            self.assertTrue(dlg.info.text())
        dlg.reject()

    def test_explicit_repair_after_failed_model_start(self):
        for ui in ("ru", "en"):
            with self.subTest(ui=ui), patch.object(cloud, "key", return_value=""), patch.object(
                models, "download", side_effect=[OSError("test"), None]
            ) as download:
                self.db.save(dict(engine="local", model="tiny", device="cpu", ui=ui))
                cfg = self.w.dictation_cfg()
                self.w.show_engine_status(cfg, "CPU")
                d = hub.Settings(self.w, 2)
                self.addCleanup(d.deleteLater)
                d.resize(744, 468)
                d.show()
                QTest.qWait(20)
                self.assertTrue(d.loadbtn.isHidden())
                self.w.show_engine_status(cfg, "Model error · InvalidData")
                QTest.qWait(15)
                self.assertTrue(d.loadbtn.isVisible())
                self.assertIn("заново" if ui == "ru" else "again", d.loadbtn.text().lower())
                self.assertFalse(d.removebtn.isEnabled())
                self.assertNotIn("InvalidData", d.info.text())
                self.assertNotIn("InvalidData", self.w.status)
                download.assert_not_called()
                picker = d.controls["model"]
                picker.setCurrentIndex(picker.findData("small"))
                self.assertTrue(d.loadbtn.isHidden())
                picker.setCurrentIndex(picker.findData("tiny"))
                self.assertTrue(d.loadbtn.isVisible())
                for failed in (True, False):
                    d.loadbtn.click()
                    for _ in range(50):
                        if not d.jobs:
                            break
                        QTest.qWait(10)
                    self.assertFalse(d.jobs)
                    self.assertEqual(download.call_args.args[0], "tiny")
                    self.assertEqual(d.loadbtn.isVisible(), failed)
                    self.assertTrue(d.savebtn.isEnabled())
                self.assertEqual(download.call_count, 2)
                self.assertEqual(self.db.cfg["model"], "tiny")
                d.reject()
                self.w.show_engine_status(cfg, "CPU")
                reopened = hub.Settings(self.w, 2)
                self.addCleanup(reopened.deleteLater)
                self.assertTrue(reopened.loadbtn.isHidden())
                reopened.reject()

    def test_sleep_cancels_queued_model_preparation_and_audio(self):
        gate, entered = threading.Event(), threading.Event()

        def occupied():
            entered.set()
            gate.wait(4)
        self.w.pipe.worker.submit(occupied)
        self.assertTrue(entered.wait(2))
        with patch.object(self.w.pipe.speech, "warm") as warm, patch.object(self.w.pipe, "infer") as infer:
            try:
                self.w.prepare_model()
                self.w.prepare_model()
                for _ in range(12):
                    self.w.hotkey("hold")
                    s = self.w.active
                    job = self.w.pipe.enqueue(s, np.ones(3200, dtype="f"))
                    self.w.hotkey("cancel")
                    self.assertTrue(job.cancelled())
                self.w.power_changed(True)
            finally:
                gate.set()
                self.w.pipe.worker.submit(lambda: None).result(3)
            warm.assert_not_called()
            infer.assert_not_called()

    def test_password_click_disarms_pending_session(self):
        with patch.object(native, "target", return_value=None):
            self.w.hotkey("toggle")
            s = self.w.active
            self.w.hotkey("toggle")
            self.assertTrue(self.w.click)
            self.w.click.poll.side_effect = native.PasswordField()
            self.w.poll_click()
        self.assertIsNone(self.w.click)
        self.assertIsNone(self.w.active)
        self.w.done(s, self.result())
        self.assertEqual(self.db.records(), [])
        self.send.assert_not_called()

    def test_no_arm_after_confirmed_focus_loss(self):
        with patch.object(native, "target", return_value=FIELD) as lookup:
            self.w.hotkey("hold")
            s = self.w.active
            self.w.hotkey("release")
            lookup.return_value = OTHER
            self.assertFalse(self.w.check_window())
            self.w.done(s, self.result())
        self.assertIsNone(self.w.click)
        self.assertFalse(self.w.click_timer.isActive())
        self.assertEqual(self.w.last, "Sample")
        self.assertEqual(len(self.db.records()), 1)
        self.send.assert_not_called()

    def test_no_more_cloud_chunks_after_first_failure(self):
        cfg = dict(storage.DEFAULTS, local=False, engine="openai", edit="off")
        s = pipeline.Session("hold", cfg, [], [])
        pipe = pipeline.Pipeline()
        self.addCleanup(pipe.worker.shutdown)
        s.capture.stream = lambda: iter([np.zeros(22*16000, dtype="f")] * 3)
        s.capture.finish()
        failures = []
        pipe.failed.connect(lambda session, reason: failures.append(reason))
        with patch.object(pipe.speech, "recognize", side_effect=ConnectionError("private")) as call:
            pipe.capture(s)
            pipe.worker.shutdown()
        self.assertEqual(len(failures), 1)
        self.assertNotIn("private", failures[0])
        self.assertEqual(call.call_count, 1)

    def test_no_keyboard_scan_after_hold_is_confirmed(self):
        pressed = {17, 91}
        count = 0

        def state(key):
            nonlocal count
            count += 1
            return 0x8000 if key in pressed else 0
        # The controller under test is real, only dispatch into user32 is replaced.
        fake = self.w.keys
        fake.pairs = {10: "hold"}
        fake.registered = {"cancel": 3003}
        fake.bindings = {"hold": (10, 0), "cancel": (0, 27)}
        fake.pair_down = 0
        fake.pair_blocked = fake.suspended = False
        fake.callback = self.w.hotkey
        fake.modifier_mask = RealHotkeys.modifier_mask
        with (patch.object(native.u, "GetAsyncKeyState", state),
              patch.object(native, "mask_start_menu"), patch.object(native, "target", return_value=FIELD)):
            RealHotkeys.poll_pair(fake)
            s = self.w.active
            s.started -= 1
            count = 0
            for _ in range(100):
                RealHotkeys.poll_pair(fake)
            print("User32 queries (100 hold ticks)", count)
            self.assertEqual(count, 600)  # five modifier queries + only the configured cancel key
            pressed.add(65)
            RealHotkeys.poll_pair(fake)
            self.assertIs(s, self.w.active)
            self.assertFalse(s.capture.stop.is_set())
            pressed.remove(91)
            RealHotkeys.poll_pair(fake)
            self.assertTrue(s.capture.stop.is_set())

    def test_hold_cancel_requires_correct_key_and_mask(self):
        from types import SimpleNamespace
        sample = SimpleNamespace(registered={"cancel": 3003},
                                 bindings={"hold": (2, 121), "cancel": (4, 27)})
        with patch.object(native.u, "GetAsyncKeyState", lambda key: 0x8000 if key == 27 else 0):
            self.assertTrue(native._cancel_while_held(sample, 6))
            for mask in (0, 2, 4, 7, 10, 14):
                self.assertFalse(native._cancel_while_held(sample, mask))
            sample.bindings["hold"] = (2, 27)
            self.assertFalse(native._cancel_while_held(sample, 6))
            sample.bindings["hold"] = (2, 121)
            sample.registered.clear()
            self.assertFalse(native._cancel_while_held(sample, 6))

    def test_quick_chord_keeps_other_shortcuts_available(self):
        pressed = {17, 91}
        fake = self.w.keys
        fake.pairs = {10: "hold"}
        fake.registered = {"cancel": 3003}
        fake.bindings = {"hold": (10, 0), "cancel": (0, 27)}
        fake.pair_down = 0
        fake.pair_blocked = fake.suspended = False
        fake.callback = self.w.hotkey
        fake.modifier_mask = RealHotkeys.modifier_mask
        with (patch.object(native.u, "GetAsyncKeyState", lambda k: 0x8000 if k in pressed else 0),
              patch.object(native, "mask_start_menu")):
            RealHotkeys.poll_pair(fake)
            session = self.w.active
            self.assertIsNotNone(session)
            pressed.add(65)
            RealHotkeys.poll_pair(fake)
            self.assertTrue(session.capture.cancel.is_set())
            self.assertIsNone(self.w.active)
            self.assertTrue(fake.pair_blocked)

    def test_incomplete_paste_releases_only_injected_modifiers(self):
        for delivered, expected in ((1, [17]), (2, [86, 17]), (3, [17])):
            with self.subTest(delivered=delivered):
                sent = []
                def stub(n, data, stride):
                    sent.append([(x.vk, x.flags) for x in data])
                    return delivered if len(sent) == 1 else n
                with patch.object(native.u, "SendInput", side_effect=stub):
                    with self.assertRaises(native.UncertainInput):
                        real_shortcut()
                self.assertEqual(sent[1:], [[(key, 2) for key in expected]])

    def test_update_errors_have_safe_localized_feedback(self):
        import errno
        from PySide6.QtWidgets import QDialog, QPushButton, QLabel
        import updates

        for exc, markers in (
            (OSError(errno.ENOSPC, "SECRET"), ("диске", "disk")),
            (OSError(errno.ENAMETOOLONG, "SECRET"), ("путь", "path")),
            (PermissionError("SECRET"), ("доступ", "permission")),
            (ValueError("SECRET"), ("подпис", "signature")),
        ):
            for language, marker in zip(("ru", "en"), markers):
                with self.subTest(exc=type(exc).__name__, ui=language):
                    self.db.save({"ui": language})
                    dlg = QDialog(self.w)
                    dlg.check_update = QPushButton(dlg)
                    dlg.check_update.setEnabled(False)
                    dlg.update_status = QLabel(dlg)
                    dlg.release_source = lambda: "mock"
                    dlg.show()
                    with patch.object(updates, "stage", side_effect=exc):
                        self.w.stage_release("mock", {}, self.w.cancel_update, dlg)
                        for _ in range(100):
                            if not self.w.updating:
                                break
                            QTest.qWait(8)
                    text = dlg.update_status.text()
                    self.assertTrue(dlg.check_update.isEnabled())
                    dlg.close()
                    self.assertNotIn("SECRET", text)
                    self.assertIn(marker, text.lower())
                    self.assertIsNone(self.w.pending_update)

    def test_cancelled_update_ignores_stale_download_but_allows_retry(self):
        from PySide6.QtWidgets import QDialog, QPushButton, QLabel

        dialog = QDialog(self.w)
        dialog.check_update = QPushButton(dialog)
        dialog.check_update.setEnabled(False)
        dialog.update_status = QLabel(dialog)
        dialog.release_source = lambda: "mock"
        dialog.show()
        stop = threading.Event()
        stop.set()
        self.w.updating = True
        self.w.on_release(("mock", dialog, stop, "downloaded", ("no.exe", {})))
        self.assertIsNone(self.w.pending_update)
        self.assertFalse(self.w.shutting)
        self.assertTrue(dialog.check_update.isEnabled())
        dialog.close()

    def test_bad_shortcut_does_not_expose_raw_config_or_remove_working_keys(self):
        for ui, marker in (("ru", "клавиш"), ("en", "shortcut")):
            fake = Mock(names=RealHotkeys.names)
            with self.assertRaises(ValueError) as err:
                RealHotkeys.bind(fake, dict(storage.DEFAULTS, hold="SECRET+SECRET", ui=ui))
            self.assertNotIn("SECRET", str(err.exception))
            self.assertIn(marker, str(err.exception).lower())
            fake.clear.assert_not_called()

    def test_temporary_cpu_model_is_visible_but_not_saved(self):
        for ui, marker in (("ru", "временно"), ("en", "temporar")):
            self.db.save(dict(model="turbo", power="balanced", device="auto", ui=ui))
            cfg = self.w.warming_cfg = self.w.dictation_cfg()
            with (patch.object(models, "cuda_installed", return_value=False),
                  patch.object(models, "ready", side_effect=lambda name: name == "tiny")):
                self.w.warmed(cfg, "CPU")
            self.assertEqual(self.db.cfg["model"], "turbo")
            self.assertIn("Tiny", self.w.status)
            self.assertIn(marker, self.w.status.lower())

    def test_expiry_forgets_saved_repeat_and_waiting_click(self):
        import time

        with patch.object(storage.time, "time", return_value=time.time() - 3 * 86400):
            self.w.last_record = self.db.add("past", "Past", 1, "synthetic", 100)
        self.w.last = "Past"
        self.w.await_field()
        self.assertIsNotNone(self.w.click)
        self.db.cfg["days"] = 1
        self.w.prune_history()
        self.assertEqual(self.db.records(), [])
        self.assertIsNone(self.w.last_record)
        self.assertFalse(self.w.last)
        self.assertIsNone(self.w.click)
        self.w.hotkey("repeat")
        self.send.assert_not_called()

    def test_warmup_hints_only_for_active_recordings(self):
        for active, verifying in ((False, False), (True, False), (True, True)):
            argv = ["main.py"] + (["--verify"] if verifying else [])
            self.w.active = Mock() if active else None
            try:
                with (patch.object(sys, "argv", argv),
                      patch.object(self.w.pipe.speech, "warm") as warm):
                    self.w.prepare_model()
                    self.w.pipe.worker.submit(lambda: 0).result(4)
                    self.assertEqual(warm.call_count, 1)
                    self.assertEqual(warm.call_args.kwargs.get("recording", False), active and not verifying)
            finally:
                self.w.active = None

    def test_update_confirmation_defaults_to_not_installing(self):
        from PySide6.QtWidgets import QDialog, QPushButton, QLabel, QMessageBox
        import updates

        dialog = QDialog(self.w)
        dialog.check_update = QPushButton(dialog)
        dialog.update_status = QLabel(dialog)
        dialog.release_source = lambda: "mock"
        dialog.show()
        data = {"format": "fixture", "version": "9.0.0"}
        with (patch.object(updates, "INSTALLED", True),
              patch.object(updates, "download_size", return_value=12345),
              patch.object(QMessageBox, "question", return_value=QMessageBox.No) as confirm,
              patch.object(self.w, "stage_release", side_effect=AssertionError)):
            self.w.on_release(("mock", dialog, self.w.cancel_update, "checked", data))
        self.assertEqual(confirm.call_args.args[-1], QMessageBox.No)
        self.assertFalse(self.w.shutting)
        self.assertIsNone(self.w.pending_update)
        dialog.close()

    def test_password_never_defers_or_records(self):
        for classic in (True, False):
            with self.subTest(classic=classic):
                element = Mock(CurrentIsPassword=True, CurrentHasKeyboardFocus=True)
                element.GetRuntimeId.return_value = FIELD.runtime
                auto = Mock()
                auto.GetFocusedElement.return_value = element
                with (patch.object(native, "automation", auto),
                      patch.object(native.win32gui, "GetClassName", return_value="Edit" if classic else "Chrome"),
                      patch.object(native.win32gui, "GetWindowLong", return_value=0x20)):
                    self.w.hotkey("hold")
                    s = self.w.active
                    self.assertIsNotNone(s)
                    self.w.hotkey("release")
                    self.w.done(s, self.result())
                self.assertIsNone(self.w.active)
                self.assertIsNone(self.w.click)
                self.assertFalse(self.w.click_timer.isActive())
                self.assertTrue(s.capture.cancel.is_set())
                self.assertTrue(s.destination_ready.is_set())
                self.assertFalse(self.w.last)
                self.assertEqual(self.db.records(), [])
                self.send.assert_not_called()
                element.GetCurrentPropertyValue.assert_not_called()

    def test_change_during_history_or_before_dispatch_stops_click(self):
        for fault in ("history", "last_probe", "identity_lost", "deadline", "closed", "changed_back"):
            with self.subTest(fault=fault), patch.object(native, "target", return_value=FIELD) as lookup:
                self.w.hotkey("hold")
                s = self.w.active
                self.w.hotkey("release")
                original = self.db.add

                def add(*a, **kwargs):
                    row = original(*a, **kwargs)
                    if fault == "history":
                        lookup.return_value = OTHER
                    return row

                if fault in ("last_probe", "changed_back"):
                    probes = iter([FIELD, FIELD, OTHER])
                    lookup.side_effect = lambda *a, **k: next(probes, FIELD if fault == "changed_back" else OTHER)
                if fault == "identity_lost":
                    lookup.side_effect = OSError("no snapshot")
                with (patch.object(self.db, "add", add),
                      patch.object(native, "modifiers", return_value=fault == "deadline"),
                      patch.object(native, "focus", return_value=None if fault == "closed" else FIELD.identity)):
                    self.w.done(s, self.result(), modifier_deadline=0)
                    if fault in ("closed", "identity_lost"):
                        QTest.qWait(260)
                self.assertIsNone(self.w.active)
                self.assertIsNone(self.w.click)
                self.assertFalse(self.w.click_timer.isActive())
                self.assertEqual(self.w.last, "Sample")
                self.send.assert_not_called()

    def test_no_capture_of_a_different_field_after_uia_timeout(self):
        native.FieldClick.return_value.poll.return_value = None
        for recovered in (FIELD, OTHER, None):
            with self.subTest(recovered=recovered), patch.object(native, "target", side_effect=OSError()) as lookup:
                self.w.hotkey("toggle")
                s = self.w.active
                self.w.hotkey("toggle")
                lookup.side_effect = None
                lookup.return_value = recovered
                QTest.qWait(230)
                self.assertTrue(s.destination_ready.is_set())
                self.assertIsNone(s.target)
                self.w.done(s, self.result())
                # A recovered snapshot alone never authorizes input. Only a
                # new explicit click can choose a destination after the timeout.
                self.assertIsNotNone(self.w.click)
                self.assertEqual(self.w.overlay.display.call_args.args[0], "waiting")
                self.send.assert_not_called()
                self.w.hotkey("cancel")
                self.assertIsNone(self.w.click)

    def test_unknown_release_waits_and_only_sends_on_verified_click(self):
        for history, early in ((True, False), (False, True)):
            with self.subTest(history=history):
                self.db.save({"history": history})
                native.FieldClick.return_value.poll.return_value = None
                self.w.hotkey("hold")
                s = self.w.active
                with patch.object(native, "focus", return_value=None):
                    self.w.hotkey("release")
                self.assertIsNone(s.target)
                self.assertIsNotNone(self.w.click)
                self.send.reset_mock()
                self.send.side_effect = lambda count, *rest: count
                with patch.object(native, "target", return_value=OTHER):
                    if early:
                        self.w.click.poll.return_value = OTHER
                        self.w.poll_click()
                        self.assertEqual(s.clicked, OTHER)
                    self.w.done(s, self.result())
                    if not early:
                        self.send.assert_not_called()
                        self.assertEqual(self.w.overlay.display.call_args.args[0], "waiting")
                        self.w.click.poll.return_value = OTHER
                        self.w.poll_click()
                    self.w.poll_click()
                    self.send.assert_called_once()
                    self.assertIsNone(self.w.click)
                    self.assertEqual(self.w.overlay.display.call_args.args[0], "success")

    def test_snapshot_missing_through_all_retries_needs_a_fresh_click(self):
        native.FieldClick.return_value.poll.return_value = None
        with patch.object(native, "target", side_effect=native.FocusUnavailable) as lookup:
            self.w.hotkey("hold")
            s = self.w.active
            self.w.hotkey("release")
            QTest.qWait(260)
            self.assertTrue(s.destination_ready.is_set())
            self.w.done(s, self.result())
            self.assertIsNotNone(self.w.click)
            lookup.side_effect = None
            lookup.return_value = OTHER
            self.w.poll_click()
            self.send.assert_not_called()
            self.send.side_effect = lambda count, *rest: count
            self.w.click.poll.return_value = OTHER
            self.w.poll_click()
            self.send.assert_called_once()
            self.assertIsNone(self.w.click)

    def test_click_lookup_stall_consumes_only_this_click(self):
        self.w.last = "Sample"
        self.assertTrue(self.w.await_field())
        click = self.w.click
        deadline = self.w.click_until
        click.poll.side_effect = [native.FocusUnavailable, None, FIELD]
        with patch.object(native, "target", return_value=FIELD):
            self.w.poll_click()
            self.assertIs(self.w.click, click)
            self.assertEqual(self.w.click_until, deadline)
            self.w.poll_click()
            self.send.assert_not_called()
            self.send.side_effect = lambda count, *rest: count
            self.w.poll_click()
            self.send.assert_called_once()
            self.assertIsNone(self.w.click)

    def test_unknown_release_never_retargets_a_confirmed_window_change(self):
        with patch.object(native, "target", side_effect=OSError()):
            self.w.hotkey("hold")
            s = self.w.active
            self.w.hotkey("release")
            with patch.object(native, "focus", return_value=(200, 201, 202)):
                QTest.qWait(200)
            self.assertTrue(s.destination_ready.is_set())
            self.w.done(s, self.result())
            self.assertIsNone(self.w.click)
            self.send.assert_not_called()

    def test_password_on_retry_still_cancels(self):
        with patch.object(native, "target", side_effect=[native.FocusUnavailable, native.PasswordField]):
            self.w.hotkey("hold")
            s = self.w.active
            self.w.hotkey("release")
            QTest.qWait(200)
            self.assertTrue(s.capture.cancel.is_set())
            self.assertIsNone(self.w.click)
            self.assertFalse(self.w.last)
            self.assertEqual(self.db.records(), [])
            self.send.assert_not_called()

    def test_change_during_click_lookup_disarms_before_and_after_transcription(self):
        for early in (True, False):
            with self.subTest(early=early), patch.object(native, "target", return_value=None):
                self.w.hotkey("hold")
                s = self.w.active
                self.w.hotkey("release")
                if not early:
                    self.w.done(s, self.result())
                click = self.w.click
                click.poll.side_effect = [native.FocusChanged, OTHER]
                self.w.poll_click()
                if early:
                    self.assertTrue(s.focus_lost)
                    self.w.done(s, self.result())
                self.w.poll_click()
                self.assertIsNone(self.w.click)
                self.assertFalse(self.w.click_timer.isActive())
                self.send.assert_not_called()

    def test_change_during_final_uia_failure_disarms(self):
        native.FieldClick.return_value.poll.return_value = None

        def probe(*a, **k):
            if lookup.call_count == 4:
                native.focus.return_value = (200, 201, 202)
            raise native.FocusUnavailable
        with patch.object(native, "target", side_effect=probe) as lookup:
            self.w.hotkey("hold")
            s = self.w.active
            self.w.hotkey("release")
            QTest.qWait(260)
            self.assertTrue(s.destination_ready.is_set())
            self.w.done(s, self.result())
            self.assertIsNone(self.w.click)
            self.send.assert_not_called()

    def test_retry_after_temporarily_missing_hwnd_still_detects_password(self):
        with patch.object(native, "target", side_effect=[native.FocusUnavailable, native.PasswordField]):
            self.w.hotkey("hold")
            s = self.w.active
            self.w.hotkey("release")
            # Miss one snapshot, then keep the original HWND stable.
            samples = iter([None])
            native.focus.side_effect = lambda: next(samples, FIELD.identity)
            QTest.qWait(260)
            self.assertTrue(s.capture.cancel.is_set())
            self.assertIsNone(self.w.click)
            self.assertFalse(self.w.last)
            self.assertEqual(self.db.records(), [])
            self.send.assert_not_called()

    def test_no_background_click_without_cancel_binding(self):
        self.db.save({"cancel": ""})
        with patch.object(native, "target", return_value=None):
            self.w.hotkey("hold")
            s = self.w.active
            self.w.hotkey("release")
            self.assertIsNone(self.w.click)
            self.w.done(s, self.result())
            self.assertIsNone(self.w.click)
            self.assertFalse(self.w.click_timer.isActive())
            self.assertEqual(self.w.last, "Sample")
            self.send.assert_not_called()

    def test_click_target_replaced_before_dispatch_disarms(self):
        with patch.object(native, "target", return_value=None) as lookup:
            self.w.hotkey("hold")
            s = self.w.active
            self.w.hotkey("release")
            self.w.done(s, self.result())
            self.assertIsNotNone(self.w.click)
            self.w.click.poll.return_value = FIELD
            lookup.return_value = OTHER
            self.w.poll_click()
            self.assertIsNone(self.w.click)
            self.assertFalse(self.w.click_timer.isActive())
            self.send.assert_not_called()

    def test_partial_send_disarms_pending_delivery(self):
        self.send.side_effect = None
        self.send.return_value = 1  # fewer than the requested UTF-16 events
        with patch.object(native, "target", return_value=FIELD):
            self.w.hotkey("hold")
            s = self.w.active
            self.w.hotkey("release")
            self.w.done(s, self.result())
        self.send.assert_called_once()
        self.assertIsNone(self.w.click)
        self.assertFalse(self.w.click_timer.isActive())
        self.assertEqual(len(self.db.records()), 1)
        self.assertEqual(self.w.overlay.display.call_args.args[0], "error")

    def test_refused_without_input_preserves_safe_click(self):
        self.send.side_effect = None
        self.send.return_value = 0
        with patch.object(native, "target", return_value=FIELD):
            self.w.hotkey("hold")
            s = self.w.active
            self.w.hotkey("release")
            self.w.done(s, self.result())
        self.assertIsNotNone(self.w.click)
        self.w.hotkey("cancel")
        self.assertIsNone(self.w.click)
        self.assertFalse(self.w.click_timer.isActive())

    def test_lost_focus_never_retargets_automatically(self):
        with patch.object(native, "target", return_value=FIELD) as lookup:
            self.w.hotkey("toggle")
            s = self.w.active
            self.w.hotkey("toggle")
            lookup.return_value = OTHER
            self.assertFalse(self.w.check_window())
            lookup.return_value = FIELD
            self.w.done(s, self.result())
            self.send.assert_not_called()
            self.assertEqual(self.w.last, "Sample")
            self.assertEqual(len(self.db.records()), 1)
            self.w.hotkey("cancel")

    def test_lock_or_sleep_disarms_during_recording_and_wait(self):
        with patch.object(native, "target", return_value=None):
            self.w.hotkey("toggle")
            s = self.w.active
            self.w.power_changed(True)
            self.assertTrue(s.capture.cancel.is_set())
            self.w.done(s, self.result())
            self.assertFalse(self.w.last)
            self.w.power_changed(False)
            self.w.hotkey("hold")
            s = self.w.active
            self.w.hotkey("release")
            self.w.done(s, self.result())
            self.assertIsNotNone(self.w.click)
            self.w.power_changed(True)
            self.assertIsNone(self.w.click)
            self.w.hotkey("toggle")
            self.assertIsNone(self.w.active)
            self.send.assert_not_called()

    def wm_hotkeys(self):
        pressed = set()
        self.enterContext(patch.object(native.u, "RegisterHotKey", return_value=1))
        self.enterContext(patch.object(native.u, "UnregisterHotKey", return_value=1))
        self.enterContext(patch.object(native.u, "GetAsyncKeyState",
                                       lambda vk: 0x8000 if vk in pressed else 0))
        keys = RealHotkeys(self.w.hotkey)
        self.addCleanup(setattr, self.w, "keys", self.w.keys)
        self.w.keys = keys
        self.addCleanup(keys.clear)
        keys.bind(dict(self.db.cfg, hold="Ctrl+F7", toggle="F9",
                       repeat="Ctrl+Shift+F8", cancel="Esc"))

        def press(name):
            mask, vk = keys.bindings[name]
            message = native.w.MSG()
            message.message = 0x312
            message.wParam = 3000 + keys.names.index(name)
            message.lParam = (vk << 16) | mask
            return keys.nativeEventFilter(None, ctypes.addressof(message))[0]

        return keys, pressed, press

    def test_native_cancel_during_final_uia_probe(self):
        keys, _, press = self.wm_hotkeys()
        replies = []

        def focus_probe(*args, **kwargs):
            replies.append(press("cancel"))
            return True

        with patch.object(native, "target", return_value=FIELD):
            self.w.hotkey("hold")
            session = self.w.active
            self.w.hotkey("release")
            with patch.object(native, "still_safe", side_effect=focus_probe):
                self.w.done(session, self.result())
        self.assertEqual(replies, [True])
        self.assertEqual(self.w.overlay.display.call_args.args[0], "cancelled")
        self.assertNotIn("cancel", keys.registered)
        self.send.assert_not_called()

    def test_native_cancel_owner_survives_stale_lookup_exception(self):
        keys, _, press = self.wm_hotkeys()
        self.w.last = "Sample"
        def stale_lookup(*args, **kwargs):
            self.w.hotkey("toggle")
            raise OSError("old provider")
        with patch.object(native, "target", side_effect=stale_lookup):
            self.assertTrue(press("repeat"))
        self.assertIsNotNone(self.w.active)
        self.assertEqual(self.w.active.mode, "toggle")
        self.send.assert_not_called()
        self.assertTrue(press("cancel"))
        self.assertIsNone(self.w.active)
        self.assertNotIn("cancel", keys.registered)

    def test_native_cancel_no_lingering_claim_after_failed_lookup(self):
        keys, _, press = self.wm_hotkeys()
        self.w.last = "Sample"
        with patch.object(native, "target", side_effect=OSError("bad provider")):
            self.assertTrue(press("repeat"))
        self.assertIsNone(self.w.active)
        self.assertFalse(self.w.repeat_pending)
        self.assertNotIn("cancel", keys.registered)
        self.assertEqual(self.w.overlay.display.call_args.args[0], "error")
        self.send.assert_not_called()

    def test_explicit_repair_rechecks_only_chosen_model_in_eco_and_game(self):
        for power, game in (("balanced", True), ("eco", False)):
            for saved in (True, False):
                for repaired in (True, False):
                    with self.subTest(power=power, game=game, saved=saved, repaired=repaired):
                        self.db.save(dict(engine="local", model="tiny", device="cpu", power=power, game=game))
                        model = pipeline.effective(self.w.dictation_cfg())["model"]
                        self.w.failed_model = model
                        dlg = Mock(reloaded={model if repaired else "small"})
                        dlg.exec.return_value = saved
                        self.w.warm.reset_mock()
                        with (patch.object(hub, "Settings", return_value=dlg),
                              patch.object(self.w, "open_window"), patch.object(self.w, "build")):
                            self.w.settings(2)
                        if repaired:
                            self.w.warm.assert_called_once_with(force=True)
                        elif saved:
                            self.w.warm.assert_called_once_with()
                        else:
                            self.w.warm.assert_not_called()

    def test_native_cancel_during_repeat_resolution_and_insert(self):
        keys, _, press = self.wm_hotkeys()
        for phase in ("resolve", "dispatch"):
            with self.subTest(phase=phase):
                replies = []
                self.w.last = "Sample"
                def resolve(*args, **kwargs):
                    if phase == "resolve":
                        replies.append(press("cancel"))
                    return FIELD

                def is_safe(*args, **kwargs):
                    replies.append(press("cancel"))
                    return True

                with patch.object(native, "target", side_effect=resolve), patch.object(
                    native, "still_safe", side_effect=is_safe
                ):
                    self.assertTrue(press("repeat"))
                self.assertEqual(replies, [True])
                self.send.assert_not_called()
                self.assertFalse(self.w.repeat_pending)
                self.assertNotIn("cancel", keys.registered)

    def test_native_cancel_with_repeat_modifiers_down(self):
        keys, pressed, press = self.wm_hotkeys()
        self.w.last = "Sample"
        pressed.update([16, 17])
        with patch.object(native, "target", return_value=FIELD), patch.object(
            native, "modifiers", side_effect=lambda: bool(pressed & {16, 17})
        ):
            self.assertTrue(press("repeat"))
            self.assertTrue(self.w.repeat_pending)
            pressed.add(27)
            QTest.qWait(68)
            pressed.clear()
            QTest.qWait(68)
        self.send.assert_not_called()
        self.assertFalse(self.w.repeat_pending)
        self.assertNotIn("cancel", keys.registered)

    def test_native_cancel_owner_survives_reentrant_recording(self):
        keys, _, press = self.wm_hotkeys()
        self.w.last = "Sample"
        def new_dictation(*args, **kwargs):
            self.w.hotkey("toggle")
            return True
        with patch.object(native, "target", return_value=FIELD), patch.object(
            native, "still_safe", side_effect=new_dictation
        ):
            self.assertTrue(press("repeat"))
        self.assertIsNotNone(self.w.active)
        self.send.assert_not_called()
        self.assertTrue(press("cancel"))
        self.assertIsNone(self.w.active)
        self.assertNotIn("cancel", keys.registered)

    def test_native_cancel_does_not_consume_other_combinations(self):
        keys, pressed, press = self.wm_hotkeys()
        self.w.last = "Sample"
        self.send.side_effect = None
        self.send.return_value = 12
        pressed.update([16, 17, 18, 27])
        with patch.object(native, "target", return_value=FIELD), patch.object(
            native, "modifiers", side_effect=lambda: bool(pressed & {16, 17})
        ):
            self.assertTrue(press("repeat"))
            QTest.qWait(68)
            self.assertTrue(self.w.repeat_pending)
            pressed.clear()
            QTest.qWait(68)
        self.send.assert_called_once()
        self.assertNotIn("cancel", keys.registered)

    def test_stale_repeat_cannot_cross_cancel(self):
        self.w.last = "Sample"
        with (patch.object(native, "target", return_value=FIELD),
              patch.object(native, "modifiers", return_value=True)):
            self.w.hotkey("repeat")
            self.w.hotkey("cancel")
        with patch.object(native, "target", return_value=FIELD):
            QTest.qWait(65)
        self.send.assert_not_called()

    def test_mic_errors_use_actionable_distinct_hints(self):
        for lang in ("en", "ru"):
            self.db.save({"ui": lang})
            messages = set()
            for code in ("DeviceGone", "NoFrames", "CaptureOverflow", "DeviceStopped", "PortAudioError"):
                self.w.hotkey("hold")
                self.w.failed(self.w.active, "mic:" + code)
                self.assertIsNone(self.w.active)
                state, _, message = self.w.overlay.display.call_args.args
                self.assertEqual(state, "unavailable")
                self.assertNotIn(code, message)
                self.assertGreater(len(message), 10)
                messages.add(message)
            self.assertEqual(len(messages), 5)


class Input(unittest.TestCase):
    def test_same_window_different_field_before_send(self):
        with (patch.object(native, "focus", return_value=FIELD.identity),
              patch.object(native, "target", side_effect=[FIELD, OTHER]),
              patch.object(native, "modifiers", return_value=False),
              patch.object(native.u, "SendInput", return_value=12) as send):
            self.assertFalse(native.Paste().insert(FIELD, "Sample"))
            send.assert_not_called()

    def test_unicode_never_injects_enter(self):
        sent = []
        def check(count, buf, stride):
            sent.extend((x.scan, x.flags, x.vk) for x in buf)
            return count
        value = "Hello, гусь 🪿! こんにちは"
        with patch.object(native.u, "SendInput", side_effect=check):
            native.unicode_input(value)
            with self.assertRaises(ValueError):
                native.unicode_input("line\nnext")
        self.assertEqual(len(sent), len(value.encode("utf-16-le")))
        self.assertTrue(all(flags in (4, 6) and vk == 0 for scan, flags, vk in sent))
        self.assertEqual(b"".join(scan.to_bytes(2, "little")
                        for scan, _, _ in sent[::2]).decode("utf-16-le"), value)

    def test_cancelled_cloud_session_never_sends_first_long_chunk(self):
        cfg = dict(storage.DEFAULTS, local=False, engine="openai", edit="off")
        s = pipeline.Session("hold", cfg, [], [])
        pipe = pipeline.Pipeline()
        self.addCleanup(pipe.worker.shutdown)
        called = threading.Event()
        def infer(*args):
            called.set()
            return "text"
        def stream():
            yield np.zeros(22*16000, dtype="f")
            called.wait(0.08)
            s.capture.finish(True)
        s.capture.stream = stream
        with patch.object(pipe.speech, "recognize", side_effect=infer):
            pipe.capture(s)
        self.assertFalse(called.is_set())

    def test_cloud_waits_for_release_guard(self):
        cfg = dict(storage.DEFAULTS, local=False, engine="openai", edit="off")
        s = pipeline.Session("hold", cfg, [], [])
        pipe = pipeline.Pipeline()
        self.addCleanup(pipe.worker.shutdown)
        s.capture.stream = lambda: iter([np.zeros(16000, dtype="f")])
        s.destination_ready.clear()
        s.capture.finish()
        called = threading.Event()
        with patch.object(pipe.speech, "recognize", side_effect=lambda *a: called.set() or "text"):
            worker = threading.Thread(target=pipe.capture, args=(s,), daemon=True)
            worker.start()
            try:
                early = called.wait(0.12)
            finally:
                s.destination_ready.set()
                worker.join(3)
            self.assertFalse(early)
            self.assertTrue(called.is_set())
            self.assertFalse(worker.is_alive())

    def test_lock_and_suspend_are_independent(self):
        keys = native.Hotkeys(Mock())
        self.addCleanup(keys.clear)
        transition = keys.power_changed = Mock()
        keys.session_hwnd = 123
        def event(code, param, window=123):
            msg = native.w.MSG()
            msg.message, msg.wParam, msg.hWnd = code, param, window
            keys.nativeEventFilter(None, ctypes.addressof(msg))
        with patch.object(native.Hotkeys, "modifier_mask", return_value=0):
            event(0x2B1, 7, 999)
            self.assertFalse(keys.suspended)
            event(0x2B1, 7)
            self.assertTrue(keys.suspended)
            event(0x218, 4)
            event(0x218, 7)
            self.assertTrue(keys.suspended)
            event(0x2B1, 8)
            self.assertFalse(keys.suspended)
            event(0x2B1, 4)
            self.assertTrue(keys.suspended)
            event(0x2B1, 3)
            self.assertFalse(keys.suspended)
        self.assertEqual([x.args[0] for x in transition.call_args_list],[True, False, True, False])


if __name__ == "__main__":
    unittest.main(verbosity=2)
