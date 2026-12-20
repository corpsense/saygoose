"""PortAudio capture, with callbacks restricted to buffering and metering."""

import io
import queue
import threading
import time
import wave

import numpy as np
import sounddevice as sd

RATE = 16000


def wav(x):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", ""))
        w.writeframes((x.clip(-1, 1) * 32767).astype("<i2").tobytes())
    return buf.getvalue()


def devices():
    apis = sd.query_hostapis()
    return {
        f"{d['name']} · {apis[d['hostapi']]['name']}": d["index"]
        for d in sd.query_devices()
        if d["max_input_channels"] > 0
    }


def refresh_devices() -> dict[str, int]:
    """Refresh PortAudio's cached list on the initializing thread, between streams."""
    if threading.current_thread() is not threading.main_thread():
        raise RuntimeError("Refresh from the main thread")
    if not Capture._device_lock.acquire(blocking=False):
        raise BlockingIOError
    try:
        # sounddevice 0.5.x caches the PortAudio device list at initialization.
        if sd._initialized == 1:
            sd._terminate()
        if sd._initialized == 0:
            sd._initialize()
        else:
            raise RuntimeError("PortAudio in use")
        return devices()
    finally:
        Capture._device_lock.release()


def prepare(x, cfg):
    if not len(x):
        return x
    x = x - x.mean()
    if cfg["noise"] and x.size > 1024:
        # Soft spectral attenuation, conservative floor to preserve consonants.
        n = 512
        y = np.pad(x, (n, n))
        frames = np.lib.stride_tricks.sliding_window_view(y, n)[::256]
        win = np.sqrt(np.hanning(n)).astype("f")
        spec = np.fft.rfft(frames * win)
        mag = np.abs(spec)
        floor = np.percentile(mag, 10, axis=0)
        mask = np.clip(1 - 0.8 * floor / (mag + 1e-8), 0.28, 1)
        mask[:, :3] *= 0.25
        block = np.fft.irfft(spec * mask) * win
        result = np.zeros_like(y)
        for i, b in enumerate(block):
            result[i * 256 : i * 256 + n] += b
        x = result[n : n + len(x)]
    peak = np.max(np.abs(x))
    return (x * min(4, max(1, 0.5 / (peak + 1e-7))) * cfg["gain"] / 100).clip(-1, 1).astype("f")


class Capture:
    # A second tap can arrive while PortAudio is still closing the first stream.
    _device_lock = threading.Lock()

    def __init__(self, cfg):
        self.cfg = cfg
        self.stop = threading.Event()
        self.cancel = threading.Event()
        self.frames = queue.Queue(maxsize=3000)
        self.meter = 0
        self.meter_at = 0.0
        self.first = None
        self.painted = None
        self.hands_free = False
        self.error = False
        self.released = None

    def finish(self, cancel=False):
        if cancel:
            self.cancel.set()
        if self.released is None:
            self.released = time.perf_counter()
        self.stop.set()

    def callback(self, data, count, clock, status):
        if self.first is None:
            self.first = time.perf_counter()
        if status.input_overflow:
            self.error = True
        x = data[:, 0].copy()
        self.meter = float(np.sqrt(np.mean(x * x)))
        self.meter_at = time.perf_counter()
        try:
            self.frames.put_nowait(x)
        except queue.Full:
            self.error = True

    def stream(self):
        with self._device_lock:
            yield from self._read_stream()

    def _read_stream(self):
        if self.cancel.is_set():
            return
        index = devices().get(self.cfg["mic"]) if self.cfg["mic"] else None
        if self.cfg["mic"] and index is None:
            raise OSError("Устройство отключено")
        opts = dict(
            device=index, channels=1, dtype="float32", latency="low", callback=self.callback
        )
        try:
            stream = sd.InputStream(samplerate=RATE, blocksize=320, **opts)
        except sd.PortAudioError:
            rate = int(sd.query_devices(index, "input")["default_samplerate"])
            stream = sd.InputStream(samplerate=rate, blocksize=rate // 50, **opts)
        if self.cancel.is_set():
            stream.close()
            return
        with stream:
            ending = None
            while not self.cancel.is_set():
                if self.stop.is_set() and ending is None:
                    ending = time.perf_counter() + 0.09
                if ending and time.perf_counter() >= ending:
                    break
                if self.error or not stream.active:
                    raise OSError("Потеря аудио")
                try:
                    yield self.convert(self.frames.get(timeout=0.7), stream.samplerate)
                except queue.Empty:
                    raise OSError("Нет сигнала устройства")
        while not self.cancel.is_set() and not self.frames.empty():
            yield self.convert(self.frames.get_nowait(), stream.samplerate)

    @staticmethod
    def convert(x, rate):
        if rate == RATE:
            return x
        return np.interp(
            np.arange(round(len(x) * RATE / rate)) * rate / RATE, np.arange(len(x)), x
        ).astype("f")
