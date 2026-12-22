"""Deterministic cancellation and dispatch barriers. No device, service or credential access."""
import io
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

src = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(src))
lab = tempfile.TemporaryDirectory()
for k in list(os.environ):
    if k.endswith("_HOME"):
        del os.environ[k]
for k in ("TEMP", "TMP", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "HOME"):
    os.environ[k] = lab.name
sys.modules["sounddevice"] = Mock()

import audio, cloud, editing, engine_host, pipeline, speech, storage

assert storage.ROOT.parent == Path(lab.name)
assert all(Path(m.__file__).parent == src for m in (audio, cloud, editing, engine_host, pipeline, speech, storage))
CFG = dict(storage.DEFAULTS, local=False, engine="openai", edit="off")
SIGNAL = np.sin(np.arange(16000, dtype="f") / 8)


class CloudBoundary(unittest.TestCase):
    def setUp(self):
        for obj, func in ((cloud.win32cred, "CredRead"), (cloud.win32cred, "CredWrite"),
                          (cloud.win32cred, "CredDelete"), (audio.sd, "InputStream")):
            guard = self.enterContext(patch.object(obj, func, side_effect=AssertionError))
            self.addCleanup(guard.assert_not_called)
        self.token = self.enterContext(patch.object(cloud, "key", return_value="fixture"))
        self.http = self.enterContext(patch.object(cloud, "client"))
        self.send = self.http.return_value.post
        self.send.return_value.json.return_value = {"text": "Test", "choices": [{"message": {"content": "Test"}}]}
        self.stop = threading.Event()

    def vad(self, samples, **kwargs):
        return [{"start": 80, "end": len(samples)-80}]

    def serve(self, vad=None, samples=SIGNAL):
        # Even with cloud mode explicitly enabled the ASR process must remain offline.
        data = io.BytesIO()
        engine_host.send(data, dict(bytes=samples.nbytes, partial=False, hints="", cfg=CFG))
        data.write(samples.tobytes())
        data.seek(0)
        out = io.BytesIO()
        with patch.dict(sys.modules, {"faster_whisper.vad": SimpleNamespace(get_speech_timestamps=vad or self.vad)}):
            engine_host._serve(speech.Speech(), data, out)
        out.seek(0)
        self.token.assert_not_called()
        self.send.assert_not_called()
        return out

    def test_worker_returns_exact_prepared_wav_without_accessing_provider(self):
        out = self.serve()
        response = engine_host.receive(out)
        wave = audio.wav(audio.prepare(SIGNAL, CFG)[80:-80])
        self.assertEqual(response["wav_size"], len(wave))
        self.assertEqual(out.read(), wave)
        self.assertEqual(response["text"], "")

    def test_silence_no_upload_or_payload(self):
        out = self.serve(vad=lambda *a, **k: [])
        response = engine_host.receive(out)
        self.assertEqual(response["text"], "")
        self.assertNotIn("wav_size", response)
        self.assertFalse(out.read())

    def request(self, cfg, out, *, partial=False, cancel=None):
        host = engine_host.EngineHost()
        host.process = SimpleNamespace(stdin=io.BytesIO(), stdout=out, kill=Mock(), poll=lambda:None,
                                       wait=lambda **kw:0)
        self.addCleanup(host.close)
        return host.recognize(SIGNAL, cfg, partial, "", cancel or self.stop)

    def test_cancel_during_local_vad_sends_nothing(self):
        def vad(*a, **kw):
            self.stop.set()
            return self.vad(*a, **kw)
        out = self.serve(vad)
        self.assertFalse(self.request(CFG, out))
        self.token.assert_not_called()
        self.send.assert_not_called()

    def test_worker_payload_requires_consent_and_an_exact_byte_bound(self):
        for cfg, partial, size in ((dict(CFG, private=True), False, 50),
                                   (dict(CFG, local=True), False, 50),
                                   (dict(CFG, engine="local"), False, 50),
                                   (CFG, True, 50), (CFG, False, 90000),
                                   (CFG, False, -1), (CFG, False, False),
                                   (CFG, False, 46)):
            with self.subTest(local=cfg["local"], size=size, partial=partial):
                out = io.BytesIO()
                engine_host.send(out, dict(text="", device="OpenAI", second="", reviews=0, wav_size=size))
                out.seek(0)
                with self.assertRaises((PermissionError, ValueError, EOFError)):
                    self.request(cfg, out, partial=partial)
        self.token.assert_not_called()
        self.send.assert_not_called()

    def test_one_upload_preserves_exact_wav(self):
        self.assertEqual(self.request(CFG, self.serve()), "Test")
        self.send.assert_called_once()
        self.assertEqual(self.send.call_args.args[0], "audio/transcriptions")
        self.assertEqual(self.send.call_args.kwargs["files"]["file"][1],
                         audio.wav(audio.prepare(SIGNAL, CFG)[80:-80]))

    def test_editor_cancel_after_dictionary_does_not_read_key(self):
        cfg = dict(CFG, engine="local", edit="openai")
        replace = editing.replace_terms
        def during(*args, **kwargs):
            self.stop.set()
            return replace(*args, **kwargs)
        with patch.object(editing, "replace_terms", during):
            editing.process("Test", cfg, "", [], [], cancel=self.stop)
        self.assertTrue(self.stop.is_set())
        self.token.assert_not_called()
        self.http.assert_not_called()

    def test_cancel_while_preparing_http(self):
        real_client = self.http.return_value
        for phase in ("before", "key", "client"):
            for editor in (False, True):
                with self.subTest(phase=phase, editor=editor):
                    self.token.reset_mock()
                    self.http.reset_mock()
                    self.stop.clear()
                    if phase == "before":
                        self.stop.set()
                    self.token.side_effect = lambda: (self.stop.set() if phase=="key" else None) or "fixture"
                    self.http.side_effect = lambda: (self.stop.set() if phase=="client" else None) or real_client
                    with self.assertRaises(InterruptedError):
                        if editor:
                            cloud.edit(dict(CFG, edit="openai"), "", "Test", cancel=self.stop)
                        else:
                            cloud.recognize(CFG, b"wave", cancel=self.stop)
                    if phase=="before":
                        self.token.assert_not_called()
                    if phase!="client":
                        self.http.assert_not_called()
                    self.send.assert_not_called()


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2)
    finally:
        lab.cleanup()
