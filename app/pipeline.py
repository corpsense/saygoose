import threading
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter as now

import numpy as np
from PySide6.QtCore import QObject, Signal

from audio import RATE, Capture, pcm16, wav_blocks
from editing import process, terms_for
from engine_host import EngineHost, effective
from models import GIGA, label
from speech import MIN_TAIL, split_at_pause


class _InputFailure(Exception):
    """Classify only errors raised by the capture stream as device failures."""


def _frames(capture):
    try:
        yield from capture.stream()
    except Exception as exc:
        raise _InputFailure(type(exc).__name__) from None


class Session:
    def __init__(self, mode, cfg, terms, snippets):
        self.started = now()
        self.mode = mode
        self.cfg = cfg.copy()
        self.terms = terms
        self.snippets = snippets
        self.target = None
        self.clicked = None
        self.focus_retries = 0
        self.destination_ready = threading.Event()
        self.destination_ready.set()
        self.focus_lost = False
        self.practice = False
        self.capture = Capture(cfg)
        self.times = {}
        self.jobs = []
        self.partial = None
        self.reviewed = False

    def cancel(self):
        self.capture.finish(True)
        self.destination_ready.set()
        if self.partial is not None:
            self.partial.cancel()
        for job in tuple(self.jobs):
            job.cancel()

    def wants_preview(self) -> bool:
        # Only the practice window displays partial transcripts.
        return self.practice and self.cfg["engine"] == "local"

    def stamp(self, name, at=None):
        self.times.setdefault(name, round(1000 * ((at or now()) - self.started), 1))


class Pipeline(QObject):
    done = Signal(object, object)
    failed = Signal(object, str)
    warmed = Signal(object, str)
    preview = Signal(object, str)

    def __init__(self):
        super().__init__()
        self.speech = EngineHost()
        self.worker = ThreadPoolExecutor(1, thread_name_prefix="asr")
        self.warm_job = None

    def _submit(self, action):
        # ThreadPoolExecutor can queue the callable before starting its first
        # thread. If start fails, a later successful submit must not revive it.
        gate = threading.RLock()

        def run():
            with gate:
                work = action
            if work is not None:
                return work()

        with gate:
            try:
                return self.worker.submit(run)
            except (RuntimeError, OSError):
                action = None
                raise

    def close_engine(self, *, interrupt=False):
        # Ordinary idle cleanup drains the queue. Only suspend and exit
        # can interrupt work, after the controller has cancelled the session.
        finish = self.speech.prepare_close() if interrupt else self.speech.close
        try:
            self._submit(finish)
        except (RuntimeError, OSError):
            # With one worker a failed first start has no concurrent inference.
            finish()

    def cancel_warm(self):
        if self.warm_job is not None:
            self.warm_job.cancel()
            self.warm_job = None

    def warm(self, cfg, *, recording=False):
        def run():
            english = cfg.get("ui") == "en"
            try:
                if recording:
                    self.speech.warm(effective(cfg), recording=True)
                else:
                    self.speech.warm(effective(cfg))
                result = self.speech.device
            except FileNotFoundError:
                result = "Download a model" if english else "Загрузите модель"
            except Exception as e:
                result = ("Model error · " if english else "Ошибка модели · ") + type(e).__name__
            self.warmed.emit(cfg, result)

        # The newest request supersedes pending (not already running) warmups.
        # This queue is owned by the Qt thread, just like sleep and shutdown.
        self.cancel_warm()
        try:
            self.warm_job = self._submit(run)
        except (RuntimeError, OSError):
            self.warmed.emit(cfg, "Model error · Worker unavailable")

    def start(self, s):
        s.cfg = effective(s.cfg)
        threading.Thread(target=self.capture, args=(s,), daemon=True).start()

    def infer(self, s, x, partial=False):
        if s.capture.cancel.is_set() or (partial and s.capture.stop.is_set()):
            return ""
        app = s.target.app if s.target else ""
        hints = ", ".join(terms_for(s.terms, app).values())
        count = self.speech.reviews
        result = self.speech.recognize(x, s.cfg, partial, hints, s.capture.cancel)
        if self.speech.reviews > count:
            s.reviewed = True
        if partial and result and not s.capture.stop.is_set() and not s.capture.cancel.is_set():
            s.stamp("partial")
            self.preview.emit(s, result)
        return result

    def enqueue(self, s, samples, *, partial=False):
        # A cancelled work item may sit behind a slow model for a while.
        # Release its references to the session and audio without waiting for ASR.
        pending = [s, samples]

        def run():
            session, data = pending
            pending.clear()
            return self.infer(session, data, partial)

        job = self._submit(run)
        job.add_done_callback(lambda _: pending.clear())
        if partial:
            s.partial = job
        else:
            s.jobs.append(job)
        # Match Session.cancel even if it ran between submit and registration.
        if s.capture.cancel.is_set():
            job.cancel()
        return job

    def capture(self, s):
        chunks = []
        # Convert completed ASR segments instead of retaining a second,
        # unbounded collection of float32 frames until the final release.
        keep_audio = (
            s.cfg["audio"] is True and s.cfg["history"] is True
            and not s.cfg.get("private") and not s.practice
        )
        archive = []
        # Local ASR may run while speaking. A cloud request is irreversible, so
        # wait for explicit release and destination checks even on long sessions.
        deferred = []
        cloud = s.cfg["engine"] == "openai"
        count = total = 0
        split_after = 22 * RATE
        next_preview = None
        attempts = 0
        preview = s.wants_preview()
        try:
            if s.capture.cancel.is_set():
                return
            for x in _frames(s.capture):
                if s.capture.cancel.is_set():
                    return
                s.stamp("capture", s.capture.first)
                chunks.append(x)
                count += len(x)
                total += len(x)
                level = float(np.sqrt(np.mean(np.square(x)))) if preview else 0
                if next_preview is None and level > 0.002:
                    s.stamp("signal")
                    # Give the decoder speech, not just leading silence and the first phoneme.
                    next_preview = count / RATE + 0.30
                if count >= split_after:
                    if split_after == 22 * RATE:
                        buf = np.concatenate(chunks)
                        chunks.clear()
                        index = split_at_pause(buf)
                    else:
                        # Reuse the window already joined, keeping extra frames
                        # for the next chunk without copying this block again.
                        buf = chunks.pop(0)
                        index = split_at_pause(buf, buffered=count - len(buf))
                    if index == len(buf):
                        # If released now, decode the whole block exactly once.
                        # Otherwise retry after at most a quarter of a second.
                        chunks.insert(0, buf)
                        split_after = 22 * RATE + MIN_TAIL
                        continue
                    split_after = 22 * RATE
                    if keep_audio:
                        archive.append(pcm16(buf[:index]))
                    if cloud:
                        deferred.append(buf[:index])
                    else:
                        self.enqueue(s, buf[:index])
                    chunks.insert(0, buf[index:])
                    count -= index
                    next_preview = None
                    attempts = 0
                elif (
                    next_preview is not None
                    and count >= next_preview * RATE
                    and preview
                    and (not s.partial or s.partial.done())
                    and (self.speech.device == "CUDA" or s.cfg["model"] == GIGA)
                    and (level > 0.002 or attempts == 0)
                    and not s.capture.stop.is_set()
                ):
                    try:
                        self.enqueue(s, np.concatenate(chunks[-180:]), partial=True)
                    except (RuntimeError, OSError, MemoryError):
                        # A preview is optional. Keep the final utterance.
                        preview = False
                        continue
                    attempts += 1
                    next_preview = count / RATE + (
                        0.18 if attempts <= 3 and "partial" not in s.times else 1.6
                    )
        except _InputFailure as err:
            if not s.capture.cancel.is_set():
                self.failed.emit(s, "mic:" + str(err))
            return
        except Exception:
            if not s.capture.cancel.is_set():
                self.failed.emit(s, "Processing interrupted · try again" if s.cfg.get("ui") == "en"
                                 else "Обработка прервана · повторите")
            return
        if s.capture.cancel.is_set():
            return
        s.stamp("closed")
        try:
            if cloud:
                s.destination_ready.wait()
                if s.capture.cancel.is_set() or not s.capture.stop.is_set():
                    return
            if chunks:
                deferred.append(np.concatenate(chunks) if len(chunks) > 1 else chunks[0])
                if keep_audio:
                    archive.append(pcm16(deferred[-1]))
                chunks.clear()
            for part in deferred:
                if s.capture.cancel.is_set():
                    return
                job = self.enqueue(s, part)
                if cloud:
                    # Do not submit the rest of the recording after a failed request.
                    job.result()
            deferred.clear()
            raw = " ".join(filter(None, [f.result() for f in s.jobs])).strip()
            s.stamp("recognized")
            # Finish capturing immediately, but wait for the release-time app context.
            s.destination_ready.wait()
            if s.capture.cancel.is_set():
                return
            if not raw:
                msg = "No speech detected" if s.cfg.get("ui") == "en" else "Речь не обнаружена"
                self.failed.emit(s, msg)
                return
            output, fallback = process(
                raw, s.cfg, s.target.app if s.target else "", s.terms, s.snippets, cancel=s.capture.cancel
            )
            s.stamp("edited")
            if s.capture.cancel.is_set():
                return
            engine = (
                s.cfg["cloud_model"]
                if s.cfg["engine"] == "openai"
                else label(s.cfg["model"]) + " · " + self.speech.device
            )
            if s.reviewed:
                engine += " + Whisper turbo"
            audio = wav_blocks(archive) if archive else None
            self.done.emit(
                s,
                dict(
                    raw=raw,
                    text=output,
                    duration=total / RATE,
                    engine=engine,
                    audio=audio,
                    fallback=fallback,
                ),
            )
        except Exception:
            if s.capture.cancel.is_set():
                return
            en = s.cfg.get("ui") == "en"
            if cloud:
                msg = "Check connection and cloud key" if en else "Проверьте сеть и ключ облака"
            else:
                msg = "Processing failed · check model" if en else "Ошибка обработки · проверьте модель"
            self.failed.emit(s, msg)
