import os
import re
import sys
import threading
from difflib import SequenceMatcher
from itertools import pairwise
from pathlib import Path

import numpy as np

from audio import RATE, prepare, wav
import models
from models import GIGA, ready
from storage import MODELS

dlls = []
for folder in (Path(sys.executable).parent / "Lib/site-packages/nvidia").glob("*/bin"):
    os.environ["PATH"] = str(folder) + os.pathsep + os.environ["PATH"]
    dlls.append(os.add_dll_directory(str(folder)))
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["HF_HUB_OFFLINE"] = "1"


HYBRID_WORD = re.compile(r"(?i)[a-z][а-яё]|[а-яё][a-z]")


def reviewed_text(first: str, alternative: str) -> str:
    """Only take a second pass that keeps surrounding words and numbers intact."""
    if not HYBRID_WORD.search(first) or HYBRID_WORD.search(alternative):
        return first
    if not re.search("[A-Za-z]", alternative) or re.findall(r"\d+", first) != re.findall(
        r"\d+", alternative
    ):
        return first
    if not 0.55 <= len(alternative) / len(first) <= 1.65:
        return first
    original = re.findall(r"\w+", first.casefold())
    candidate = re.findall(r"\w+", alternative.casefold())
    matched = 0
    for op, i, j, a, b in SequenceMatcher(None, original, candidate, autojunk=False).get_opcodes():
        if op == "equal":
            matched += j - i
        elif op != "replace" or not all(HYBRID_WORD.search(token) for token in original[i:j]):
            return first
        elif b - a > (j - i) * 3 or any(
            not re.fullmatch(r"[a-z0-9_]+", token)
            and not (a < pos < b - 1 and token in {"в", "и", "на"})
            for pos, token in enumerate(candidate[a:b], a)
        ):
            return first
        elif not any(re.search("[a-z]", token) for token in candidate[a:b]):
            return first
    return alternative if matched >= 2 else first


class Speech:
    def __init__(self, use_draft=True):
        self.use_draft = use_draft
        self.review = None
        self.reviews = 0
        self.model = None
        self.loaded = None
        self.lock = threading.RLock()
        self.draft = None
        self.device = ""

    def warm(self, cfg):
        with self.lock:
            if cfg["engine"] == "openai":
                if cfg["local"]:
                    raise PermissionError("Облако отключено")
                self.model = self.loaded = self.draft = self.review = None
                self.device = "OpenAI"
                return
            name = cfg["model"]
            review = bool(name == GIGA and cfg.get("review"))
            target = (name, cfg["device"], review)
            if self.loaded == target:
                return
            if not ready(name):
                raise FileNotFoundError(name)
            if name == GIGA:
                import onnx_asr
                import onnxruntime as rt
                from faster_whisper.vad import get_speech_timestamps

                self.model = self.loaded = self.draft = self.review = None
                opts = rt.SessionOptions()
                opts.intra_op_num_threads = 5
                opts.inter_op_num_threads = 1
                opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
                model = onnx_asr.load_model(
                    "gigaam-v4-e2e-ctc",
                    path=MODELS / name,
                    quantization="int8",
                    sess_options=opts,
                    providers=["CPUExecutionProvider"],
                )
                blank = np.zeros(RATE, dtype="f")
                get_speech_timestamps(blank)
                model.recognize(blank)
                if review:
                    self.review = Speech(use_draft=False)
                    try:
                        self.review.warm(self.review_config(cfg))
                    except (OSError, ValueError, RuntimeError, ImportError):
                        self.review = None
                self.model, self.loaded, self.device = model, target, "CPU"
                return
            import ctranslate2
            from faster_whisper import WhisperModel
            from faster_whisper.vad import get_speech_timestamps

            self.model = self.loaded = self.draft = self.review = None
            # A working NVIDIA driver alone does not provide cuBLAS or cuDNN.
            use_gpu = (cfg["device"] != "cpu" and models.cuda_installed()
                       and ctranslate2.get_cuda_device_count() > 0)
            if not use_gpu and cfg["device"] == "cuda":
                raise RuntimeError("CUDA недоступна")
            for device in ["cuda", "cpu"] if use_gpu else ["cpu"]:
                try:
                    model = WhisperModel(
                        str(MODELS / name),
                        device=device,
                        compute_type="float16" if device == "cuda" else "int8",
                        cpu_threads=5,
                        local_files_only=True,
                    )
                    blank = np.zeros(RATE, dtype="f")
                    get_speech_timestamps(blank)
                    list(model.transcribe(blank, language="ru", beam_size=1, temperature=0)[0])
                    self.model, self.loaded, self.device = model, target, device.upper()
                    if self.use_draft and device == "cuda" and name != "tiny" and ready("tiny"):
                        try:
                            self.draft = WhisperModel(
                                str(MODELS / "tiny"),
                                device=device,
                                compute_type="float16",
                                local_files_only=True,
                            )
                            list(
                                self.draft.transcribe(
                                    blank, language="ru", beam_size=1, temperature=0
                                )[0]
                            )
                        except (OSError, ValueError, RuntimeError):
                            self.draft = None
                    break
                except (RuntimeError, OSError):
                    if device == "cpu" or cfg["device"] != "auto":
                        raise

    @staticmethod
    def review_config(cfg):
        return dict(
            cfg,
            model="turbo",
            engine="local",
            local=True,
            language="auto",
            mixed=cfg["mixed"],
            profile="balanced",
            review=False,
            device="auto",
        )

    def recognize(self, x, cfg, partial=False, hints=""):
        if len(x) < 1600:
            return ""
        with self.lock:
            self.warm(cfg)
            from faster_whisper.vad import get_speech_timestamps

            original = x
            x = prepare(x, cfg)
            spans = get_speech_timestamps(
                x,
                threshold=cfg["vad"] / 100,
                min_speech_duration_ms=64,
                min_silence_duration_ms=500,
                speech_pad_ms=260,
            )
            if not spans and not partial:
                return ""
            auto = cfg["language"] == "auto" or (cfg["engine"] == "local" and cfg["model"] == GIGA)
            split = auto and cfg["mixed"] and not partial and cfg["engine"] == "local"
            parts = phrase_ranges(spans, len(x), split)
            if cfg["engine"] == "openai":
                if partial:
                    return ""
                import cloud

                start, end = parts[0]
                return cloud.recognize(cfg, wav(x[start:end]))
            if cfg["model"] == GIGA:
                first = " ".join(
                    self.model.recognize(x[a:b], sample_rate=RATE).strip() for a, b in parts
                ).strip()
                if not partial and self.review and HYBRID_WORD.search(first):
                    self.reviews += 1
                    try:
                        other = self.review.recognize(
                            original, self.review_config(cfg), hints=hints
                        )
                        return reviewed_text(first, other)
                    except (OSError, ValueError, RuntimeError):
                        return first
                return first
            beam = 1 if partial else {"fast": 1, "balanced": 3, "accuracy": 5}[cfg["profile"]]
            decoder = self.draft if partial and self.draft is not None else self.model
            output = []
            for start, end in parts:
                segments, _ = decoder.transcribe(
                    x[start:end],
                    task="transcribe",
                    language=None if auto else cfg["language"],
                    beam_size=beam,
                    temperature=0,
                    condition_on_previous_text=False,
                    hotwords=hints[:260] or None,
                    without_timestamps=True,
                    max_new_tokens=80 if partial else None,
                )
                output.extend(s.text.strip() for s in segments if s.text.strip())
            return " ".join(output)


def phrase_ranges(spans: list[dict], size: int, split: bool) -> list[tuple[int, int]]:
    """Preserve short pauses within phrases. VAD already pads both edges by 260 ms."""
    if not spans:
        return [(0, size)]
    start, end = spans[0]["start"], spans[-1]["end"]
    ranges = []
    if split:
        for previous, current in pairwise(spans):
            stop, resume = previous["end"], current["start"]
            if resume - stop >= int(0.6 * RATE) and min(stop - start, end - resume) >= RATE:
                ranges.append((start, stop))
                start = resume
    return ranges + [(start, end)]


def split_at_pause(x):
    """Choose lowest energy 100 ms near the boundary of a long utterance."""
    start = 18 * RATE
    energies = (x[start : 22 * RATE].reshape(-1, 1600) ** 2).mean(axis=1)
    return start + int(np.argmin(energies)) * 1600 + 800
