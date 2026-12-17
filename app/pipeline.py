import threading
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter as now

import numpy as np
from PySide6.QtCore import QObject, Signal

from audio import RATE, Capture, wav
from editing import process, terms_for
from engine_host import EngineHost, effective
from models import GIGA, label
from speech import split_at_pause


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

    def warm(self, cfg):
        def run():
            english = cfg.get("ui") == "en"
            try:
                self.speech.warm(effective(cfg))
                result = self.speech.device
            except FileNotFoundError:
                result = "Download a model" if english else "Загрузите модель"
            except Exception as e:
                result = ("Model error · " if english else "Ошибка модели · ") + type(e).__name__
            self.warmed.emit(cfg, result)

        self.worker.submit(run)

    def start(self, s):
        s.cfg = effective(s.cfg)
        threading.Thread(target=self.capture, args=(s,), daemon=True).start()

    def infer(self, s, x, partial=False):
        if s.capture.cancel.is_set() or (partial and s.capture.stop.is_set()):
            return ""
        app = s.target.app if s.target else ""
        hints = ", ".join(terms_for(s.terms, app).values())
        count = self.speech.reviews
        result = self.speech.recognize(x, s.cfg, partial, hints)
        if self.speech.reviews > count:
            s.reviewed = True
        if partial and result and not s.capture.stop.is_set():
            s.stamp("partial")
            self.preview.emit(s, result)
        return result

    def capture(self, s):
        chunks = []
        archive = []
        count = total = 0
        next_preview = None
        attempts = 0
        try:
            if s.capture.cancel.is_set():
                return
            for x in s.capture.stream():
                if s.capture.cancel.is_set():
                    return
                s.stamp("capture", s.capture.first)
                chunks.append(x)
                count += len(x)
                total += len(x)
                if s.cfg["audio"] and s.cfg["history"]:
                    archive.append(x)
                level = float(np.sqrt(np.mean(np.square(x)))) if s.wants_preview() else 0
                if next_preview is None and level > 0.002:
                    s.stamp("signal")
                    # Give the decoder speech, not just leading silence and the first phoneme.
                    next_preview = count / RATE + 0.30
                if count >= 22 * RATE:
                    buf = np.concatenate(chunks)
                    index = split_at_pause(buf)
                    s.jobs.append(self.worker.submit(self.infer, s, buf[:index]))
                    chunks = [buf[index:]]
                    count = len(chunks[0])
                    next_preview = None
                    attempts = 0
                elif (
                    next_preview is not None
                    and count >= next_preview * RATE
                    and s.wants_preview()
                    and (not s.partial or s.partial.done())
                    and (self.speech.device == "CUDA" or s.cfg["model"] == GIGA)
                    and (level > 0.002 or attempts == 0)
                    and not s.capture.stop.is_set()
                ):
                    s.partial = self.worker.submit(
                        self.infer, s, np.concatenate(chunks[-180:]), True
                    )
                    attempts += 1
                    next_preview = count / RATE + (
                        0.18 if attempts <= 3 and "partial" not in s.times else 1.6
                    )
        except Exception as err:
            self.failed.emit(s, "mic:" + type(err).__name__)
            return
        if s.capture.cancel.is_set():
            return
        s.stamp("closed")
        if chunks:
            s.jobs.append(self.worker.submit(self.infer, s, np.concatenate(chunks)))
        try:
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
                raw, s.cfg, s.target.app if s.target else "", s.terms, s.snippets
            )
            s.stamp("edited")
            engine = (
                s.cfg["cloud_model"]
                if s.cfg["engine"] == "openai"
                else label(s.cfg["model"]) + " · " + self.speech.device
            )
            if s.reviewed:
                engine += " + Whisper turbo"
            audio = wav(np.concatenate(archive)) if archive else None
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
        except Exception as e:
            msg = "Processing error" if s.cfg.get("ui") == "en" else "Ошибка обработки"
            self.failed.emit(s, msg + " · " + type(e).__name__)
