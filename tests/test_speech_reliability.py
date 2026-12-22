"""Synthetic-only capture, decoder, IPC and model replacement regressions."""

import hashlib
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

import httpx2 as http
import numpy as np

import audio
import engine_host
import models
import speech
from storage import DEFAULTS


class CaptureSafety(unittest.TestCase):
    def setUp(self):
        self.cap = audio.Capture(dict(DEFAULTS, mic=""))
        self.device = MagicMock(active=True, samplerate=audio.RATE)
        self.open = self.enterContext(
            patch.object(audio.sd, "InputStream", return_value=self.device)
        )

    def feed(self, overflow=False):
        self.cap.callback(
            np.ones((320, 1), dtype="f"), 320, None, SimpleNamespace(input_overflow=overflow)
        )

    def tearDown(self):
        self.cap.finish(True)
        self.assertFalse(audio.Capture._device_lock.locked())

    def test_ambiguous_mic_is_never_chosen_by_index(self):
        title = "USB · WASAPI"
        rows = [dict(index=i, name="USB", hostapi=0, max_input_channels=1) for i in (0, 1)]
        with patch.object(audio.sd, "query_hostapis", return_value=[dict(name="WASAPI")]), patch.object(
                audio.sd, "query_devices", return_value=rows):
            choices = audio.devices()
            self.assertTrue(choices.ambiguous)
            self.assertEqual(choices.duplicates, {title})
            self.assertNotIn(title, choices)
            for key in (title, title + " · #0"):
                self.cap.cfg["mic"] = key
                with self.assertRaises(audio.DeviceGone):
                    list(self.cap.stream())
            self.open.assert_not_called()

    def test_device_swap_at_fallback_does_not_open_another_input(self):
        self.cap.cfg["mic"] = "USB"
        self.open.side_effect = audio.sd.PortAudioError("rate")
        with patch.object(audio, "devices", side_effect=[{"USB": 2}, {"USB": 3}]), patch.object(
                audio.sd, "query_devices", return_value={"default_samplerate": 44100}):
            with self.assertRaises(audio.DeviceGone):
                list(self.cap.stream())
            self.assertEqual(self.open.call_count, 1)

    def test_device_removed_after_open_before_start(self):
        self.cap.cfg["mic"] = "USB"
        with patch.object(audio, "devices", side_effect=[{"USB": 2}, {"Bluetooth": 2}]):
            with self.assertRaises(audio.DeviceGone):
                list(self.cap.stream())
        self.device.close.assert_called_once()
        self.device.__enter__.assert_not_called()

    def test_release_before_open(self):
        self.cap.finish()
        self.assertFalse(list(self.cap.stream()))
        self.open.assert_not_called()

    def test_release_while_opening_does_not_start_device(self):
        def opening(**kwargs):
            self.cap.finish()
            return self.device

        self.open.side_effect = opening
        self.assertFalse(list(self.cap.stream()))
        self.device.close.assert_called_once()
        self.device.__enter__.assert_not_called()

    def test_failed_start_releases_handle(self):
        self.device.__enter__.side_effect = audio.sd.PortAudioError("interrupted")
        with self.assertRaises((OSError, audio.sd.PortAudioError)):
            list(self.cap.stream())
        self.device.close.assert_called_once()

    def test_tail_has_a_hard_limit_even_while_consumer_is_busy(self):
        self.feed()
        stream = self.cap.stream()
        next(stream)
        try:
            self.cap.finish()
            with patch.object(audio.time, "perf_counter", return_value=self.cap.released + 0.04):
                self.feed()
            with patch.object(audio.time, "perf_counter", return_value=self.cap.released + 0.16):
                self.feed()
                self.assertEqual(len(list(stream)), 1)
        finally:
            stream.close()

    def test_overflow_during_close_rejects_the_utterance(self):
        self.feed()
        stream = self.cap.stream()
        next(stream)
        self.cap.finish()
        self.device.__exit__.side_effect = lambda *args: self.feed(overflow=True)
        with patch.object(audio.time, "perf_counter", return_value=self.cap.released + 0.13):
            with self.assertRaises(audio.CaptureOverflow):
                list(stream)

    def test_reject_invalid_samples(self):
        data = np.full((320, 1), np.nan, dtype="f")
        self.cap.callback(data, len(data), None, SimpleNamespace(input_overflow=False))
        with self.assertRaises(audio.CaptureOverflow):
            list(self.cap.stream())

    def test_release_while_waiting_for_driver_is_not_mistaken_for_silence(self):
        held = Mock()
        def busy(**kw):
            self.cap.finish()
            return False
        held.acquire.side_effect = busy
        with patch.object(self.cap, "_device_lock", held):
            with self.assertRaises(audio.DeviceBusy):
                list(self.cap.stream())
        held.release.assert_not_called()
        self.open.assert_not_called()

    def test_slow_input_open_is_rejected_even_when_gui_is_not_dispatching(self):
        def slow(**kwargs):
            self.cap.open_deadline = audio.time.perf_counter() - .02
            return self.device

        self.open.side_effect = slow
        with self.assertRaises(OSError):
            list(self.cap.stream())
        self.device.__enter__.assert_not_called()
        self.device.close.assert_called_once()

    def test_missing_last_frames_never_confirm_a_cut_off_utterance(self):
        self.feed()
        stream = self.cap.stream()
        next(stream)
        try:
            t = self.cap.meter_at + 1
            with patch.object(audio.time, "perf_counter", return_value=t):
                self.cap.finish()
                with self.assertRaises(OSError):
                    list(stream)
        finally:
            stream.close()

    def test_resumed_stream_cannot_hide_a_large_capture_gap(self):
        self.feed()
        with patch.object(audio.time, "perf_counter", return_value=self.cap.meter_at + 1):
            self.feed()
        self.assertTrue(self.cap.error)

    def test_a_late_timer_after_a_healthy_stop_does_not_invent_a_gap(self):
        self.feed()
        stream = self.cap.stream()
        next(stream)
        self.cap.finish()
        with patch.object(audio.time, "perf_counter", return_value=self.cap.meter_at + 2):
            self.assertEqual(list(stream), [])

    def test_split_leaves_a_decodable_final_chunk_at_every_callback_offset(self):
        # The decoder skips segments shorter than 100 ms. The quietest window
        # can otherwise end precisely 50 ms before the user releases the key.
        for extra in (0, 1, 319, 320, 640, 799, 800, 801, 960, 3199, 3200, 4000):
            data = np.full(22 * audio.RATE + extra, .25, dtype="f")
            data[22 * audio.RATE - 1600:22 * audio.RATE - 800] = 0
            cut = speech.split_at_pause(data)
            self.assertGreaterEqual(cut, 18 * audio.RATE)
            if extra < 3200:
                self.assertEqual(cut, len(data))
            else:
                self.assertEqual(cut, 22 * audio.RATE - 800)
                self.assertGreaterEqual(len(data) - cut, 4000)
            seen = []
            host = engine_host.EngineHost()
            with patch.object(host, "request", side_effect=lambda cfg, x, *a, **k: seen.append(x)):
                for part in (data[:cut], data[cut:]):
                    host.recognize(part, DEFAULTS)
            self.assertEqual(len(seen), 1 if extra < 3200 else 2)
            np.testing.assert_array_equal(np.concatenate(seen), data)

    def test_downsampling_rejects_aliases_above_nyquist(self):
        x = np.arange(4800) / 48000
        for hz in (1000, 12000):
            converted = self.cap.convert(np.sin(2 * np.pi * hz * x).astype("f"), 48000)
            self.assertEqual(len(converted), 1600)
            expected = 0 if hz == 12000 else 1 / 2**0.5
            self.assertAlmostEqual(float(np.std(converted[100:])), expected, delta=0.01)


class DecoderSafety(unittest.TestCase):
    def test_language_selection_preserves_manual_language_short_clips_and_other_versions(self):
        cfg = dict(DEFAULTS, model="tiny", device="cpu", engine="local", language="auto")
        rec = speech.Speech()
        rec.loaded = ("tiny", "cpu", False)
        rec.model = Mock()
        rec.model.model.is_multilingual = True
        rec.model.transcribe.return_value = ([SimpleNamespace(text="ok")], None)
        with patch("faster_whisper.vad.get_speech_timestamps") as vad:
            for n, lang, version, partial, fast in [
                (32000, "auto", "1.2.1", False, True),
                (32000, "auto", "1.2.1", True, False),
                (11520, "auto", "1.2.1", False, False),
                (32000, "auto", "other", False, False),
                (32000, "ru", "1.2.1", False, False),
                (32000, "en", "1.2.1", False, False),
            ]:
                vad.return_value = [{"start": 0, "end": n}]
                with patch("faster_whisper.__version__", version, create=True):
                    result = rec.recognize(np.ones(n, "f"), dict(cfg, language=lang), partial)
                self.assertEqual(result, "ok")
                kw = rec.model.transcribe.call_args.kwargs
                self.assertEqual(kw["task"], "transcribe")
                self.assertEqual(kw.get("multilingual", False), fast)
                if not fast:
                    self.assertEqual(kw["language"], None if lang == "auto" else lang)

    def test_auto_handles_driver_failure_without_changing_model(self):
        cfg = dict(DEFAULTS, engine="local", model="turbo", device="auto")
        with (
            patch.object(speech, "ready", return_value=True),
            patch.object(models, "cuda_installed", return_value=True),
            patch("ctranslate2.get_cuda_device_count", side_effect=RuntimeError("driver")),
            patch("faster_whisper.vad.get_speech_timestamps"),
            patch("faster_whisper.WhisperModel") as factory,
        ):
            factory.return_value.transcribe.return_value = ([], None)
            rec = speech.Speech()
            rec.warm(cfg)
            self.assertEqual(rec.device, "CPU")
            self.assertEqual(Path(factory.call_args.args[0]).name, "turbo")
            with self.assertRaises(RuntimeError):
                rec.warm(dict(cfg, device="cuda"))
            factory.assert_called_once()

    def test_only_previously_verified_cpu_model_can_resume_without_blank_audio(self):
        def new_process(*args, **kwargs):
            proc = Mock(stdin=io.BytesIO(), stdout=io.BytesIO())
            proc.poll.return_value = None
            engine_host.send(proc.stdout, {"text": "", "device": "CPU", "reviews": 0, "second": ""})
            proc.stdout.seek(0)
            return proc

        host = engine_host.EngineHost()
        cfg = dict(DEFAULTS, model="turbo", device="cpu", engine="local")

        def wake(target, recording=True):
            host.warm(target, recording=recording)
            stream = host.process.stdin
            stream.seek(0)
            request = engine_host.receive(stream)
            host.close()
            return request.get("recording", False)

        with (
            patch.object(engine_host.subprocess, "Popen", side_effect=new_process),
            patch.object(engine_host.sys, "argv", ["test"]),
        ):
            self.assertFalse(wake(cfg))
            self.assertTrue(wake(cfg))
            self.assertFalse(wake(cfg, recording=False))
            with patch.object(engine_host.sys, "argv", ["test", "--verify"]):
                self.assertFalse(wake(cfg))
            self.assertFalse(wake(dict(cfg, model="small")))
            self.assertFalse(wake(cfg))

    def test_silence_never_spawns_a_process(self):
        with patch.object(engine_host.subprocess, "Popen", side_effect=AssertionError):
            host = engine_host.EngineHost()
            self.assertEqual(host.recognize(np.zeros(16000, "f"), DEFAULTS), "")

    def test_partial_json_and_pcm_are_not_decoded(self):
        with self.assertRaises(EOFError):
            engine_host.receive(io.BytesIO(b"\4\0\0\0{}"))
        source = io.BytesIO()
        engine_host.send(source, {"cfg": {}, "bytes": 16, "partial": False, "hints": ""})
        source.write(b"\0" * 12)
        source.seek(0)
        model = Mock()
        with self.assertRaises(EOFError):
            engine_host._serve(model, source, io.BytesIO())
        model.recognize.assert_not_called()

    def test_suspend_interrupts_only_our_busy_process_and_allows_resume(self):
        import pipeline

        for phase in ("starting", "reading"):
            with self.subTest(phase=phase):
                pipe = pipeline.Pipeline()
                host = pipe.speech
                pending, release, finish = threading.Event(), threading.Event(), threading.Event()
                victim = Mock(stdin=io.BytesIO(), stdout=Mock())
                victim.poll.return_value = None
                victim.kill.side_effect = finish.set
                fresh = Mock(stdin=io.BytesIO(), stdout=io.BytesIO())
                fresh.poll.return_value = None
                engine_host.send(fresh.stdout, dict(text="", device="CPU", reviews=0, second=""))
                fresh.stdout.seek(0)
                children = iter((victim, fresh))

                def spawn(*args, **kwargs):
                    proc = next(children)
                    if proc is victim and phase == "starting":
                        pending.set()
                        release.wait(3)
                    return proc

                def blocked_read(n):
                    if phase == "reading":
                        pending.set()
                    finish.wait(3)
                    return b""

                victim.stdout.read.side_effect = blocked_read
                try:
                    with patch.object(engine_host.subprocess, "Popen", side_effect=spawn):
                        warm = pipe.worker.submit(host.warm, DEFAULTS)
                        self.assertTrue(pending.wait(2))
                        pipe.close_engine(interrupt=True)
                        release.set()
                        self.assertTrue(finish.wait(0.7))
                        with self.assertRaises((InterruptedError, EOFError, OSError)):
                            warm.result(timeout=2)
                        pipe.worker.submit(host.warm, DEFAULTS).result(timeout=2)
                        self.assertTrue(victim.stdin.closed)
                        victim.stdout.close.assert_called_once()
                        self.assertIs(host.process, fresh)
                        self.assertEqual(host.device, "CPU")
                        pipe.close_engine()
                        pipe.worker.submit(lambda: None).result(timeout=2)
                        fresh.kill.assert_not_called()
                        self.assertTrue(fresh.stdin.closed and fresh.stdout.closed)
                finally:
                    release.set()
                    finish.set()
                    pipe.worker.shutdown(wait=True)
                    host.close()

    def test_multiple_close_requests_cannot_start_a_stale_warmup(self):
        import pipeline

        pipe = pipeline.Pipeline()
        gate = threading.Event()
        try:
            with patch.object(engine_host.subprocess, "Popen", side_effect=AssertionError) as create:
                pipe.worker.submit(gate.wait, 3)
                pipe.close_engine(interrupt=True)
                job = pipe.worker.submit(pipe.speech.warm, DEFAULTS)
                pipe.close_engine(interrupt=True)
                gate.set()
                with self.assertRaises(InterruptedError):
                    job.result(timeout=2)
                pipe.worker.submit(lambda: None).result(timeout=2)
                create.assert_not_called()
        finally:
            gate.set()
            pipe.worker.shutdown(wait=True)

    def test_cancel_before_registration_sends_no_audio_and_skips_start(self):
        import pipeline

        for mode in ("local", "openai"):
            pipe = pipeline.Pipeline()
            self.addCleanup(pipe.worker.shutdown)
            cfg = dict(DEFAULTS, engine=mode, local=mode == "local")
            s = pipeline.Session("hold", cfg, [], [])
            data = np.ones(8000, dtype="f")
            p = Mock(stdin=io.BytesIO(), stdout=io.BytesIO())
            p.poll.return_value = None
            def spawn(*args, **kwargs):
                s.cancel()
                return p
            try:
                with patch.object(engine_host.subprocess, "Popen", side_effect=spawn) as create:
                    with patch.object(engine_host, "send", wraps=engine_host.send) as transmit:
                        self.assertEqual(pipe.infer(s, data), "")
                        transmit.assert_not_called()
                    create.assert_called_once()
                    self.assertIsNone(pipe.speech.process)
                    self.assertTrue(p.stdin.closed and p.stdout.closed)
                    create.reset_mock()
                    self.assertEqual(pipe.speech.request(cfg, data, cancel=s.capture.cancel), "")
                    create.assert_not_called()
            finally:
                pipe.speech.close()

    def test_watchdog_failure_cleans_both_pipes_and_retries(self):
        for where in ("init", "start"):
            with self.subTest(where=where):
                host = engine_host.EngineHost()
                proc = Mock(stdin=io.BytesIO(), stdout=io.BytesIO())
                proc.poll.return_value = None
                retry = Mock(stdin=io.BytesIO(), stdout=io.BytesIO())
                retry.poll.return_value = None
                engine_host.send(retry.stdout, dict(text="", device="CPU", reviews=0, second=""))
                retry.stdout.seek(0)
                with patch.object(engine_host.subprocess, "Popen", side_effect=[proc, retry]):
                    with patch.object(engine_host.threading, "Timer") as factory:
                        entry = factory if where == "init" else factory.return_value.start
                        entry.side_effect = RuntimeError("no threads")
                        with self.assertRaises(RuntimeError):
                            host.warm(DEFAULTS)
                    self.assertIsNone(host.process)
                    self.assertIsNone(host.loaded)
                    self.assertIsNone(host.probed)
                    self.assertTrue(proc.stdin.closed and proc.stdout.closed)
                    host.warm(DEFAULTS)
                    self.assertIs(host.process, retry)
                    self.assertEqual(host.device, "CPU")
                    host.close()

    def test_bad_worker_replies_cannot_mark_model_loaded(self):
        good = dict(text="", device="CPU", second="", reviews=0)
        broken = [None, [], {}, dict(good, text={}), dict(good, device=None),
                  dict(good, reviews=True), dict(good, reviews=-1), dict(good, second=[]),
                  dict(good, reviews=None), dict(good, device="unknown"), dict(good, device="OpenAI"),
                  dict(good, second="unknown"), dict(good, text="stale")]
        for reply in broken:
            with self.subTest(reply=reply):
                host = engine_host.EngineHost()
                proc = host.process = Mock(stdin=io.BytesIO(), stdout=io.BytesIO())
                proc.poll.return_value = None
                engine_host.send(proc.stdout, reply)
                proc.stdout.seek(0)
                with self.assertRaises(ValueError):
                    host.warm(DEFAULTS)
                self.assertIsNone(host.process)
                self.assertIsNone(host.loaded)
                self.assertFalse(host.device)
                self.assertTrue(proc.stdin.closed and proc.stdout.closed)

    def test_optional_tiny_loads_only_on_practice_preview(self):
        cfg = dict(DEFAULTS, engine="local", model="turbo", device="auto", language="ru")
        main, tiny = Mock(), Mock()
        main.transcribe.return_value = ([SimpleNamespace(text="final")], None)
        tiny.transcribe.return_value = ([SimpleNamespace(text="partial")], None)
        with (
            patch.object(speech, "ready", return_value=True),
            patch.object(models, "cuda_installed", return_value=True),
            patch("ctranslate2.get_cuda_device_count", return_value=1),
            patch("faster_whisper.vad.get_speech_timestamps", return_value=[dict(start=0, end=16000)]),
            patch("faster_whisper.WhisperModel", side_effect=[main, tiny]) as factory,
        ):
            rec = speech.Speech()
            rec.warm(cfg)
            signal = np.ones(16000, "f")
            self.assertEqual(rec.recognize(signal, cfg), "final")
            factory.assert_called_once()
            self.assertIsNone(rec.draft)
            for _ in range(2):
                self.assertEqual(rec.recognize(signal, cfg, partial=True), "partial")
            self.assertEqual(factory.call_count, 2)
            self.assertTrue(factory.call_args.kwargs["local_files_only"])
            self.assertEqual(Path(factory.call_args.args[0]).name, "tiny")
            self.assertEqual(rec.recognize(signal, cfg), "final")

    def test_failed_draft_does_not_reload_or_disable_primary(self):
        cfg = dict(DEFAULTS, engine="local", model="turbo", device="auto", language="ru")
        main = Mock()
        main.transcribe.return_value = ([SimpleNamespace(text="final")], None)
        with (
            patch.object(speech, "ready", return_value=True),
            patch.object(models, "cuda_installed", return_value=True),
            patch("ctranslate2.get_cuda_device_count", return_value=1),
            patch("faster_whisper.vad.get_speech_timestamps", return_value=[dict(start=0, end=16000)]),
            patch("faster_whisper.WhisperModel", side_effect=[main, RuntimeError("draft")]) as factory,
        ):
            rec = speech.Speech()
            for partial in (False, True, True, False):
                self.assertEqual(rec.recognize(np.ones(16000, "f"), cfg, partial), "final")
            self.assertEqual(factory.call_count, 2)
            self.assertIsNone(rec.draft)
            self.assertEqual(rec.device, "CUDA")

    def test_ipc_does_not_send_unrelated_preferences(self):
        host = engine_host.EngineHost()
        proc = host.process = Mock(stdin=io.BytesIO(), stdout=io.BytesIO())
        proc.poll.return_value = None
        engine_host.send(proc.stdout, {"text": "", "device": "CPU", "reviews": 0, "second": ""})
        proc.stdout.seek(0)
        host.request(dict(DEFAULTS, private=True, prompt="sample", rules={"x": 1}), hints="test")
        proc.stdin.seek(0)
        request = engine_host.receive(proc.stdin)
        self.assertTrue(request["cfg"]["private"])
        self.assertTrue(request["cfg"]["local"])
        self.assertTrue({"rules", "prompt", "setup_id"}.isdisjoint(request["cfg"]))
        self.assertEqual(request["hints"], "")
        host.close()


class ModelRecovery(unittest.TestCase):
    def setUp(self):
        work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(models, "MODELS", work))
        self.dest = work / "tiny"
        self.dest.mkdir()
        self.files = {"config.json": b"{}", "tokenizer.json": b"[]", "model.bin": b"weights"}
        self.rev = "d90ca5fe260221311c53c58e660288d3deb8d356"
        for name in self.files:
            (self.dest / name).write_bytes(b"old")
        entries = [{"rfilename": name, "size": len(data)} for name, data in self.files.items()]
        entries[-1]["lfs"] = {"sha256": hashlib.sha256(self.files["model.bin"]).hexdigest()}
        self.meta = json.dumps({"sha": self.rev, "siblings": entries}).encode()
        self.part = self.dest / (self.rev + "-0.chunk")
        self.blocked = None
        self.downloads = 0

    def transfer(self, switch=""):
        def get(client, url, headers=None, cancelled=None):
            if "?blobs" in url:
                return self.meta
            k = url.rsplit("/", 1)[-1]
            if switch == "folder" and k == "config.json":
                self.blocked = self.dest.parent
            if switch == "part" and k == "tokenizer.json":
                self.blocked = self.part
            if k == "model.bin":
                self.downloads += 1
            return self.files[k]

        with patch.object(models, "fetch", side_effect=get), patch.object(
            Path, "is_junction", lambda p: p == self.blocked
        ):
            models._download(None, "tiny", lambda _: None, threading.Event())

    def test_folder_changed_during_download_no_new_writes_or_cleanup(self):
        calls = []
        def checked(operation):
            def check(p, *args, **kwargs):
                if self.blocked:
                    calls.append((operation.__name__, p.name))
                return operation(p, *args, **kwargs)
            return check

        with (patch.object(Path, "write_bytes", checked(Path.write_bytes)),
              patch.object(Path, "open", checked(Path.open)),
              patch.object(Path, "unlink", checked(Path.unlink)),
              patch.object(models.shutil, "rmtree") as cleanup):
            with self.assertRaises(PermissionError):
                self.transfer("folder")
            self.assertFalse(calls)
            cleanup.assert_not_called()

    def test_resumed_part_changed_during_transfer_must_not_be_read_or_removed(self):
        self.part.write_bytes(self.files["model.bin"])
        read = Path.read_bytes
        touched = []
        def reading(path):
            if path == self.blocked:
                touched.append(path.name)
            return read(path)

        with patch.object(Path, "read_bytes", reading):
            with self.assertRaises(PermissionError):
                self.transfer("part")
        self.assertFalse(touched)
        self.assertTrue(self.part.exists())
        self.assertEqual((self.dest / "model.bin").read_bytes(), b"old")

    def test_transient_publish_error_reuses_download_on_retry(self):
        real = Path.replace
        def fail(p, target):
            if p.name == "model.bin" and target == self.dest / "model.bin":
                raise PermissionError
            return real(p, target)
        with patch.object(Path, "replace", fail):
            with self.assertRaises(PermissionError):
                self.transfer()
        self.assertTrue(models.ready("tiny"))
        self.assertEqual(self.downloads, 1)
        self.transfer()
        self.assertEqual(self.downloads, 1)
        self.assertTrue(models.ready("tiny"))
        self.assertFalse(self.part.exists())

    def test_incomplete_rollback_never_advertises_mixed_model_as_ready(self):
        real = Path.replace
        def fail(p, target):
            if p.name in ("model.bin", ".old-tokenizer.json"):
                raise PermissionError
            return real(p, target)
        with patch.object(Path, "replace", fail):
            with self.assertRaises(PermissionError):
                self.transfer()
        self.assertFalse(models.ready("tiny"))
        old = next(self.dest.glob(".incoming-*/.old-tokenizer.json"))
        self.assertEqual(old.read_bytes(), b"old")
        self.transfer()
        self.assertTrue(models.ready("tiny"))
        self.assertEqual(old.read_bytes(), b"old")
        for file, value in self.files.items():
            self.assertEqual((self.dest / file).read_bytes(), value)


class ModelInstallSafety(unittest.TestCase):
    def test_abort_or_checksum_failure_leaves_old_model_intact(self):
        with (
            tempfile.TemporaryDirectory() as work,
            patch.object(models, "MODELS", Path(work)),
            patch.object(http, "Client"),
        ):
            dest = Path(work) / "tiny"
            dest.mkdir()
            files = {"config.json": b"{}", "tokenizer.json": b"[]", "model.bin": b"weights"}
            pins = {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}
            entries = []
            for name, data in files.items():
                (dest / name).write_bytes(b"old")
                entries.append({"rfilename": name, "size": len(data)})
            entries[-1]["lfs"] = {"sha256": pins["model.bin"]}
            metadata = {
                "sha": "d90ca5fe260221311c53c58e660288d3deb8d356",
                "siblings": entries,
            }
            for cancel in (True, False):
                stopped = threading.Event()
                expected = pins.copy()
                if not cancel:
                    expected["model.bin"] = "0" * 64
                replies = [json.dumps(metadata).encode(), *files.values()]
                with patch.object(models, "fetch", side_effect=replies):
                    if cancel:
                        models.download("tiny", lambda _: stopped.set(), stopped, expected=expected)
                    else:
                        with self.assertRaises(OSError):
                            models.download("tiny", lambda _: None, stopped, expected=expected)
                for name in files:
                    self.assertEqual((dest / name).read_bytes(), b"old")
