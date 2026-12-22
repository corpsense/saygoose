import os
import re
import sys
import threading
from difflib import SequenceMatcher
from itertools import pairwise
from pathlib import Path

import numpy as np

import models
from audio import RATE, prepare, wav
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
    from editing import numeric_literals

    if not re.search("[A-Za-z]", alternative) or numeric_literals(first) != numeric_literals(alternative):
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
        self.draft_pending = False
        self.device = ""

    def warm(self, cfg, *, recording=False):
        with self.lock:
            if cfg["engine"] == "openai":
                if cfg.get("local") is not False or cfg.get("private"):
                    raise PermissionError("Облако отключено")
                self.model = self.loaded = self.draft = self.review = None
                self.draft_pending = False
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
                self.draft_pending = False
                opts = rt.SessionOptions()
                opts.intra_op_num_threads = models.cpu_threads()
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
            use_gpu = cfg["device"] != "cpu" and models.cuda_installed()
            if use_gpu:
                try:
                    use_gpu = ctranslate2.get_cuda_device_count() > 0
                except (RuntimeError, ValueError, OSError):
                    if cfg["device"] != "auto":
                        raise
                    use_gpu = False
            if not use_gpu and cfg["device"] == "cuda":
                raise RuntimeError("CUDA недоступна")
            for device in ["cuda", "cpu"] if use_gpu else ["cpu"]:
                try:
                    model = WhisperModel(
                        str(MODELS / name),
                        device=device,
                        compute_type="float16" if device == "cuda" else "int8",
                        cpu_threads=models.cpu_threads(),
                        local_files_only=True,
                    )
                    blank = np.zeros(RATE, dtype="f")
                    get_speech_timestamps(blank)
                    if not (recording and name == "turbo" and device == "cpu"):
                        list(model.transcribe(blank, language="ru", beam_size=1, temperature=0)[0])
                    self.model, self.loaded, self.device = model, target, device.upper()
                    self.draft_pending = self.use_draft and device == "cuda" and name != "tiny"
                    break
                except (RuntimeError, ValueError, OSError):
                    if device == "cpu" or cfg["device"] != "auto":
                        raise

    def preview_decoder(self):
        # Only the practice window uses partial text. Reserve no GPU memory
        # for it in ordinary sessions. Try at most once per loaded model.
        if self.draft_pending:
            self.draft_pending = False
            if ready("tiny"):
                from faster_whisper import WhisperModel

                try:
                    draft = WhisperModel(
                        str(MODELS / "tiny"),
                        device="cuda",
                        compute_type="float16",
                        local_files_only=True,
                    )
                    blank = np.zeros(RATE, dtype="f")
                    list(draft.transcribe(blank, language="ru", beam_size=1, temperature=0)[0])
                    self.draft = draft
                except (OSError, ValueError, RuntimeError):
                    self.draft = None
        return self.draft if self.draft is not None else self.model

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

    def recognize(self, x, cfg, partial=False, hints="", *, prepare_cloud=False):
        if len(x) < 1600 or not np.any(x):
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
                start, end = parts[0]
                prepared = wav(x[start:end])
                if prepare_cloud:
                    return prepared
                import cloud

                return cloud.recognize(cfg, prepared)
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
            decoder = self.preview_decoder() if partial else self.model
            import faster_whisper

            # In 1.2.1, multilingual detects the language on the decoder's existing
            # encoder output before building the prompt. Supplying an initial language
            # bypasses a second full encode. The analysis windows differ by one
            # mel frame, which can change detection on clipped words and previews.
            reuse = (
                auto
                and not partial
                and cfg["model"] in ("tiny", "small", "turbo")
                and getattr(faster_whisper, "__version__", None) == "1.2.1"
                and getattr(getattr(decoder, "model", None), "is_multilingual", False) is True
            )
            output = []
            for start, end in parts:
                options = {"language": None if auto else cfg["language"]}
                if reuse and RATE <= end - start <= 22 * RATE:
                    options.update(language="en", multilingual=True)
                segments, _ = decoder.transcribe(
                    x[start:end],
                    task="transcribe",
                    **options,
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


MIN_TAIL = RATE // 4


def split_at_pause(x, *, buffered=0):
    """Keep the block together until a close-to-release split leaves enough audio."""
    start = 18 * RATE
    energies = (x[start : 22 * RATE].reshape(-1, 1600) ** 2).mean(axis=1)
    midpoint = start + int(np.argmin(energies)) * 1600 + 800
    # The decoder skips <100 ms and can hallucinate words on isolated fragments.
    # Retain short endings in the same context instead of cutting the word earlier.
    return midpoint if len(x) + buffered - midpoint >= MIN_TAIL else len(x)
