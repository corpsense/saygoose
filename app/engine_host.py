"""Short-lived ASR process. Audio and transcripts only travel via anonymous pipes."""

import json
import os
import struct
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import numpy as np


def effective(cfg):
    import models

    if cfg["engine"] != "local":
        return cfg.copy()
    if cfg["power"] == "eco":
        return dict(cfg, model=models.GIGA, device="cpu", review=False)
    if cfg["model"] != models.GIGA and not models.cuda_installed():
        name = models.cpu_fallback(cfg["model"], cfg["device"]) or cfg["model"]
        return dict(cfg, model=name, device="cpu")
    return cfg.copy()


def send(stream, obj):
    data = json.dumps(obj, ensure_ascii=False).encode()
    stream.write(struct.pack("<I", len(data)) + data)
    stream.flush()


def receive(stream):
    header = stream.read(4)
    if len(header) != 4:
        raise EOFError
    size = struct.unpack("<I", header)[0]
    if size > 8000000:
        raise ValueError("Invalid message size")
    return json.loads(_read(stream, size))


def _read(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise EOFError
    return data


def _serve(model, source, sink):
    # Keep samples, hints and text local to one request while the child is idle.
    request = receive(source)
    n = request["bytes"]
    if type(n) is not int or n % 4 or not 0 <= n <= 16000 * 4 * 60:
        raise EOFError
    data = _read(source, n)
    try:
        cfg = request["cfg"]
        if n:
            samples = np.frombuffer(data, dtype=np.float32)
            if cfg["engine"] == "openai":
                text = model.recognize(samples, cfg, request["partial"], "", prepare_cloud=True)
            else:
                text = model.recognize(samples, cfg, request["partial"], request["hints"])
        else:
            model.warm(cfg, recording=request.get("recording", False))
            text = ""
        result = {
            "text": "" if isinstance(text, bytes) else text,
            "device": model.device,
            "reviews": model.reviews,
            "second": model.review.device if model.review else "",
        }
        if isinstance(text, bytes):
            if cfg["engine"] != "openai" or not text:
                raise ValueError("Unexpected audio")
            result["wav_size"] = len(text)
    except Exception as exc:
        result = {"error": type(exc).__name__}
    send(sink, result)
    if "wav_size" in result:
        sink.write(text)
        sink.flush()


def run():
    from speech import Speech

    model = Speech()
    source, sink = sys.stdin.buffer, sys.stdout.buffer
    while True:
        try:
            _serve(model, source, sink)
        except EOFError:
            break


_ASR_KEYS = (
    "engine",
    "model",
    "language",
    "device",
    "local",
    "private",
    "review",
    "noise",
    "gain",
    "vad",
    "mixed",
    "profile",
    "cloud_model",
)


class EngineHost:
    def __init__(self):
        self.process = None
        self.probed = None
        self._state_lock = threading.Lock()
        self._close_token = self._busy = None
        self.loaded = self.review = None
        self.device = ""
        self.reviews = 0

    @staticmethod
    def _stop_worker(proc):
        try:
            proc.kill()
        except OSError:
            pass  # The worker may have finished while the UI was interrupting it.

    def prepare_close(self):
        """Interrupt a blocked pipe now. Reap only on the owning ASR thread."""
        token = object()
        with self._state_lock:
            self._close_token = token
            busy = self._busy
        if busy is not None:
            self._stop_worker(busy)

        def finish():
            try:
                self.close()
            finally:
                with self._state_lock:
                    if self._close_token is token:
                        self._close_token = None

        return finish

    def close(self):
        p, self.process = self.process, None
        self.loaded = self.review = None
        self.device = ""
        self.reviews = 0
        if p:
            try:
                p.stdin.close()
                p.wait(timeout=2)
            except (OSError, subprocess.TimeoutExpired):
                p.kill()
                p.wait()
            finally:
                p.stdout.close()

    def request(self, cfg, x=None, partial=False, hints="", *, recording=False, cancel=None):
        if cancel is not None and cancel.is_set():
            return ""
        with self._state_lock:
            if self._close_token is not None:
                raise InterruptedError("Worker is closing")
        starting = not self.process or self.process.poll() is not None
        if starting:
            self.close()
            env = dict(os.environ, OMP_WAIT_POLICY="PASSIVE")
            # NumPy only handles short preprocessing kernels in the ASR worker.
            # Leave inference threads to CTranslate2 / ONNX and respect explicit limits.
            env.setdefault("OPENBLAS_NUM_THREADS", "1")
            self.process = subprocess.Popen(
                [sys.executable, "-B", "-u", str(Path(__file__).resolve())],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
                env=env,
            )
        p = self.process
        raw = b"" if x is None else memoryview(np.ascontiguousarray(x, dtype="f")).cast("B")
        settings = {key: cfg[key] for key in _ASR_KEYS if key in cfg}
        hints = hints[:260] if raw and cfg["engine"] == "local" else ""
        # A stuck driver must not block a future session indefinitely.
        timeout = None
        try:
            # A stop may arrive while Popen itself is still starting the worker.
            with self._state_lock:
                stopping = self._close_token is not None
                if not stopping:
                    self._busy = p
            if stopping:
                self._stop_worker(p)
                raise InterruptedError("Worker is closing")
            timeout = threading.Timer(90, self._stop_worker, args=(p,))
            timeout.daemon = True
            timeout.start()
            # Process creation can outlive the session. Do not write a header
            # or even a local PCM block for a cancelled recording.
            if cancel is not None and cancel.is_set():
                if starting:
                    self.close()
                return ""
            send(
                p.stdin,
                {
                    "cfg": settings,
                    "bytes": len(raw),
                    "partial": partial,
                    "hints": hints,
                    "recording": recording,
                },
            )
            if raw:
                p.stdin.write(raw)
                p.stdin.flush()
            result = receive(p.stdout)
            # Do not advertise a ready model or reuse a pipe after an invalid reply.
            if not isinstance(result, dict):
                raise ValueError("Invalid worker reply")
            if "error" in result:
                if result["error"] == "FileNotFoundError":
                    raise FileNotFoundError
                raise RuntimeError("Recognition worker failed")
            devices = ("OpenAI",) if cfg["engine"] == "openai" else ("CPU", "CUDA")
            if (
                result.get("device") not in devices
                or result.get("second") not in ("", "CPU", "CUDA")
                or type(result.get("reviews")) is not int
                or result["reviews"] < 0
                or not isinstance(result.get("text"), str)
                or (result["text"] and (not raw or cfg["engine"] == "openai"))
            ):
                raise ValueError("Invalid worker reply")
            prepared = None
            if "wav_size" in result:
                if (cfg["engine"] != "openai" or cfg.get("local") is not False
                        or cfg.get("private") or partial or not raw):
                    raise PermissionError("Unexpected audio")
                size = result["wav_size"]
                # Mono 16-bit PCM, no more samples than were sent as float32.
                if type(size) is not int or size % 2 or not 44 < size <= len(raw) // 2 + 44:
                    raise ValueError("Invalid audio size")
                prepared = _read(p.stdout, size)
        except Exception:
            self.probed = None
            self.close()
            raise
        finally:
            if timeout is not None:
                timeout.cancel()
            with self._state_lock:
                self._busy = None
        self.device = result["device"]
        self.reviews = result["reviews"]
        self.review = SimpleNamespace(device=result["second"]) if result["second"] else None
        self.loaded = self.target(cfg)
        if prepared is not None:
            # Only the parent owns the session cancellation event. Dispatch in
            # the ASR executor after local preparation, never in the worker process.
            import cloud

            if cancel is not None and cancel.is_set():
                return ""
            return cloud.recognize(cfg, prepared, cancel=cancel)
        return result["text"]

    @staticmethod
    def target(cfg):
        return cfg["engine"], cfg["model"], cfg["device"], cfg["review"]

    def is_ready(self, cfg):
        return self.loaded == self.target(cfg) and self.process is not None and self.process.poll() is None

    def warm(self, cfg, *, recording=False):
        target = self.target(cfg)
        if self.is_ready(cfg):
            return
        if self.loaded and self.loaded != target:
            self.close()
        # Only a previously verified Turbo CPU instance may skip the redundant
        # blank utterance while recording after standby. Never skip setup checks.
        resume = (
            recording
            and "--verify" not in sys.argv
            and target[:3] == ("local", "turbo", "cpu")
            and self.probed == target
            and self.process is None
        )
        self.probed = None
        self.request(cfg, recording=resume)
        self.probed = target

    def recognize(self, samples, cfg, partial=False, hints="", cancel=None):
        if len(samples) < 1600 or not np.any(samples):
            return ""
        if cancel is not None:
            return self.request(cfg, samples, partial, hints, cancel=cancel)
        return self.request(cfg, samples, partial, hints)


if __name__ == "__main__":
    # Embedded Python's search path otherwise points at the initial installation.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    run()
