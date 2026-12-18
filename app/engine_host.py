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
        name = "tiny" if models.cpu_fallback(cfg["model"], cfg["device"]) else cfg["model"]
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
    return json.loads(stream.read(size))


def run():
    from speech import Speech

    model = Speech()
    source, sink = sys.stdin.buffer, sys.stdout.buffer
    while True:
        try:
            request = receive(source)
        except EOFError:
            break
        try:
            cfg = request["cfg"]
            n = request["bytes"]
            if not 0 <= n <= 16000 * 4 * 60:
                break
            if n:
                samples = np.frombuffer(source.read(n), dtype=np.float32)
                result = model.recognize(samples, cfg, request["partial"], request["hints"])
            else:
                model.warm(cfg)
                result = ""
            send(
                sink,
                dict(
                    text=result,
                    device=model.device,
                    reviews=model.reviews,
                    second=model.review.device if model.review else "",
                ),
            )
        except Exception as exc:
            send(sink, dict(error=type(exc).__name__))


class EngineHost:
    def __init__(self):
        self.process = None
        self.loaded = self.review = None
        self.device = ""
        self.reviews = 0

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

    def request(self, cfg, x=None, partial=False, hints=""):
        if not self.process or self.process.poll() is not None:
            self.close()
            self.process = subprocess.Popen(
                [sys.executable, "-B", "-u", str(Path(__file__).resolve())],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
                env=dict(os.environ, OMP_WAIT_POLICY="PASSIVE"),
            )
        p = self.process
        raw = b"" if x is None else np.asarray(x, dtype="f").tobytes()
        # A stuck driver must not block a future session indefinitely.
        timeout = threading.Timer(90, p.kill)
        timeout.daemon = True
        timeout.start()
        try:
            send(p.stdin, dict(cfg=cfg, bytes=len(raw), partial=partial, hints=hints))
            if raw:
                p.stdin.write(raw)
                p.stdin.flush()
            result = receive(p.stdout)
        except Exception:
            self.close()
            raise
        finally:
            timeout.cancel()
        if "error" in result:
            self.loaded = None
            if result["error"] == "FileNotFoundError":
                raise FileNotFoundError
            raise RuntimeError(result["error"])
        self.device = result["device"]
        self.reviews = result["reviews"]
        self.review = SimpleNamespace(device=result["second"]) if result["second"] else None
        self.loaded = (cfg["engine"], cfg["model"], cfg["device"], cfg["review"])
        return result["text"]

    def warm(self, cfg):
        target = (cfg["engine"], cfg["model"], cfg["device"], cfg["review"])
        if self.loaded == target and self.process and self.process.poll() is None:
            return
        if self.loaded and self.loaded != target:
            self.close()
        self.request(cfg)

    def recognize(self, samples, cfg, partial=False, hints=""):
        return self.request(cfg, samples, partial, hints)


if __name__ == "__main__":
    # Embedded Python's search path otherwise points at the initial installation.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    run()
