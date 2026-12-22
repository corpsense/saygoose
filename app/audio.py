"""PortAudio capture, with callbacks restricted to buffering and metering."""

import io
import math
import queue
import threading
import time
import wave
from collections import Counter
from contextlib import contextmanager

import numpy as np
import sounddevice as sd

RATE = 16000
_TAIL_SECONDS = 0.09
_HANN = np.sqrt(np.hanning(512)).astype("f")


class DeviceGone(OSError):
    """The selected device or the default input is unavailable."""


class DeviceBusy(OSError):
    """The previous stream was still closing when the user released the key."""


class DeviceStopped(OSError):
    """An input device stopped mid-stream."""


class CaptureOverflow(OSError):
    """Audio was dropped or a buffer was invalid."""


class NoFrames(OSError):
    """The input stream did not deliver any frames."""


def pcm16(x):
    return (x.clip(-1, 1) * 32767).astype("<i2").tobytes()


def wav_blocks(blocks):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", ""))
        for block in blocks:
            w.writeframesraw(block)
    return buf.getvalue()


def wav(x):
    return wav_blocks((pcm16(x),))


class _Inputs(dict):
    """Selectable inputs. The system default can still be selected explicitly."""
    ambiguous = False
    duplicates = frozenset()


def devices():
    apis = sd.query_hostapis()
    inputs = [
        (f"{d['name']} · {apis[d['hostapi']]['name']}", d["index"])
        for d in sd.query_devices() if d["max_input_channels"] > 0
    ]
    # PortAudio indices can change after a restart or refresh. Do not treat
    # identical names within a host API as individually identifiable endpoints.
    counts = Counter(name for name, _ in inputs)
    result = _Inputs((name, index) for name, index in inputs if counts[name] == 1)
    result.duplicates = frozenset(name for name, count in counts.items() if count > 1)
    result.ambiguous = bool(result.duplicates)
    return result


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
        win = _HANN
        spec = np.fft.rfft(frames * win)
        mag = np.abs(spec)
        floor = np.percentile(mag, 10, axis=0)
        mask = np.clip(1 - 0.8 * floor / (mag + 1e-8), 0.28, 1)
        mask[:, :3] *= 0.25
        block = np.fft.irfft(spec * mask) * win
        result = np.zeros_like(y)
        # Fifty percent overlap: all even (and all odd) windows are disjoint.
        for offset in (0, 1):
            values = block[offset::2]
            start = offset * (n // 2)
            target = result[start : start + values.size].reshape(values.shape)
            target += values
        x = result[n : n + len(x)]
    peak = np.max(np.abs(x))
    return (x * min(4, max(1, 0.5 / (peak + 1e-7))) * cfg["gain"] / 100).clip(-1, 1).astype("f")


class _InputRate:
    """Resample the native fallback rate without rounding each callback separately."""

    def __init__(self, rate):
        self.rate = round(rate)
        if self.rate <= 0:
            raise DeviceGone("Устройство отключено")
        self.phase = 0
        if self.rate > RATE:
            # Remove frequencies above the output Nyquist limit before decimation.
            # A causal windowed sinc adds ~0.7 ms and needs no look-ahead.
            radius = min(128, round(self.rate * 0.0007))
            scale = 0.9 * RATE / self.rate
            kernel = np.sinc(scale * np.arange(-radius, radius + 1)) * np.hamming(2 * radius + 1)
            self.kernel = (kernel / kernel.sum()).astype("f")
            self.tail = np.zeros(2 * radius, dtype="f")

    def __call__(self, x):
        if not len(x) or self.rate == RATE:
            return x
        if self.rate > RATE:
            buf = np.concatenate((self.tail, x))
            self.tail[:] = buf[-len(self.tail) :]
            x = np.convolve(buf, self.kernel, mode="valid")
        # Work in integer ticks so the drift stays below one sample even at 11,025 Hz.
        end = len(x) * RATE
        ticks = np.arange(self.phase, end, self.rate)
        self.phase += len(ticks) * self.rate - end
        return np.interp(ticks / RATE, np.arange(len(x)), x).astype("f")


@contextmanager
def _started(stream):
    # A failed start inside __enter__ does not run __exit__.
    entered = False
    try:
        with stream:
            entered = True
            yield
    finally:
        if not entered:
            stream.close()


class Capture:
    # A second tap can arrive while PortAudio is still closing the first stream.
    DEVICE_TIMEOUT_MS = 6000
    FRAME_TIMEOUT = 0.7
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
        self.open_deadline = None

    def limit_start(self, timeout_ms=DEVICE_TIMEOUT_MS):
        self.open_deadline = time.perf_counter() + timeout_ms / 1000

    def late_start(self):
        return (self.open_deadline is not None
                and (self.first or time.perf_counter()) >= self.open_deadline)

    def missing_frames(self, now=None):
        # A silent microphone still supplies blocks. Do not silently join
        # material around a driver gap. Ignore delays after release.
        end = self.released or now or time.perf_counter()
        return bool(self.meter_at and end - self.meter_at >= self.FRAME_TIMEOUT)

    def _wake(self):
        # A stalled device may never send another callback. Wake the reader now.
        try:
            self.frames.put_nowait(None)
        except queue.Full:
            pass  # The reader is not waiting on an empty queue.

    def finish(self, cancel=False):
        if cancel:
            self.cancel.set()
        if self.released is None:
            self.released = time.perf_counter()
        self.stop.set()
        self._wake()

    def callback(self, data, count, clock, status):
        if self.cancel.is_set() or self.error:
            return
        if self.first is None and self.stop.is_set():
            return
        if status.input_overflow or count <= 0 or data.shape != (count, 1):
            self.error = True
            self._wake()
            return
        now = time.perf_counter()
        # A blocked consumer must not extend recording past the release tail.
        if self.released is not None and now >= self.released + _TAIL_SECONDS:
            return
        if self.first is None and self.open_deadline is not None and now >= self.open_deadline:
            self._wake()
            return
        if self.missing_frames(now):
            self.error = True
            self._wake()
            return
        if self.first is None:
            self.first = now
        x = data[:, 0].copy()
        energy = float(np.dot(x, x))
        if not math.isfinite(energy):
            self.error = True
            self._wake()
            return
        self.meter = math.sqrt(energy / count)
        self.meter_at = now
        try:
            self.frames.put_nowait(x)
        except queue.Full:
            self.error = True

    def stream(self):
        waiting = False
        while not self.stop.is_set():
            if self.late_start():
                raise NoFrames("Нет сигнала устройства")
            waiting = True
            if self._device_lock.acquire(timeout=0.05):
                try:
                    if self.stop.is_set():
                        break
                    yield from self._read_stream()
                finally:
                    self._device_lock.release()
                return
        if waiting and not self.cancel.is_set():
            raise DeviceBusy("Микрофон занят")

    def _read_stream(self):
        # A previous stream may still have owned the lock when this key was released.
        if self.stop.is_set():
            return
        selected = self.cfg["mic"]

        def resolve():
            if selected == "":
                return None
            try:
                return devices()[selected]
            except (sd.PortAudioError, KeyError, IndexError, TypeError) as err:
                raise DeviceGone("Устройство отключено") from err

        index = resolve()
        opts = dict(
            device=index, channels=1, dtype="float32", latency="low", callback=self.callback
        )
        if self.stop.is_set():
            return
        try:
            stream = sd.InputStream(samplerate=RATE, blocksize=320, **opts)
        except sd.PortAudioError:
            if self.stop.is_set():
                return
            try:
                rate = int(sd.query_devices(index, "input")["default_samplerate"])
                if rate <= 0:
                    raise ValueError
            except (sd.PortAudioError, KeyError, ValueError, OverflowError, TypeError) as err:
                raise DeviceGone("Устройство отключено") from err
            if self.stop.is_set():
                return
            # A device may have disappeared and another input may now occupy
            # this index. Do not retry on a new endpoint in the same gesture.
            if resolve() != index:
                raise DeviceGone("Устройство отключено")
            if self.stop.is_set():
                return
            stream = sd.InputStream(samplerate=rate, blocksize=rate // 50, **opts)
        try:
            # Construction opens a handle but __enter__ is what starts capture.
            if self.late_start():
                raise NoFrames("Нет сигнала устройства")
            if not self.stop.is_set() and resolve() != index:
                raise DeviceGone("Устройство отключено")
        except BaseException:
            stream.close()
            raise
        if self.stop.is_set():
            stream.close()
            return
        with _started(stream):
            if self.error:
                raise CaptureOverflow("Потеря аудио")
            convert = _InputRate(stream.samplerate)
            deadline = None
            while not self.cancel.is_set():
                if self.error:
                    raise CaptureOverflow("Потеря аудио")
                if not stream.active:
                    raise DeviceStopped("Потеря аудио")
                if self.late_start() or self.missing_frames():
                    raise NoFrames("Нет сигнала устройства")
                timeout = self.FRAME_TIMEOUT
                if self.stop.is_set():
                    if self.first is None:
                        return
                    # Preserve a short tail from release, not from the next callback.
                    now = time.perf_counter()
                    if deadline is None:
                        deadline = min(now, self.released or now) + _TAIL_SECONDS
                    timeout = deadline - now
                    if timeout <= 0:
                        break
                try:
                    frame = self.frames.get(timeout=timeout)
                except queue.Empty:
                    if self.cancel.is_set():
                        return
                    if self.error:
                        raise CaptureOverflow("Потеря аудио") from None
                    if not stream.active:
                        raise DeviceStopped("Потеря аудио") from None
                    if self.stop.is_set() and self.first is not None:
                        break
                    raise NoFrames("Нет сигнала устройства") from None
                if self.cancel.is_set():
                    return
                if self.error:
                    raise CaptureOverflow("Потеря аудио")
                if frame is not None:
                    yield convert(frame)
        # A callback can still report an overflow while PortAudio is closing.
        if self.error and not self.cancel.is_set():
            raise CaptureOverflow("Потеря аудио")
        while not self.cancel.is_set() and not self.frames.empty():
            frame = self.frames.get_nowait()
            if frame is not None:
                yield convert(frame)

    @staticmethod
    def convert(x, rate):
        """Convert a complete buffer. Streaming capture keeps one converter per input."""
        return _InputRate(rate)(x)
