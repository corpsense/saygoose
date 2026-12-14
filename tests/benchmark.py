"""Run against local FLEURS WAV files matched by name in test.tsv."""

import json
import re
import sys
import time
from pathlib import Path

import numpy as np
from faster_whisper.audio import decode_audio

from speech import Speech
from storage import DEFAULTS


def distance(a, b):
    prev = list(range(len(b) + 1))
    for i, c in enumerate(a, 1):
        row = [i]
        for j, d in enumerate(b, 1):
            row.append(min(row[-1] + 1, prev[j] + 1, prev[j - 1] + int(c != d)))
        prev = row
    return prev[-1]


def norm(x):
    return " ".join(re.findall(r"\w+", x.casefold().replace("ё", "е")))


if __name__ == "__main__":
    cfg = dict(DEFAULTS, model=sys.argv[1], device=sys.argv[2], profile=sys.argv[3])
    if cfg["model"] == "hybrid":
        cfg.update(model="gigaam-v4", review=True)
    root = Path(sys.argv[4] if len(sys.argv) > 4 else ".tools")
    labels = {
        r.split("\t")[1]: norm(r.split("\t")[2])
        for r in (root / "test.tsv").read_text(encoding="utf-8").splitlines()
    }
    engine = Speech()
    start = time.perf_counter()
    engine.warm(cfg)
    warm = time.perf_counter() - start
    stats = np.zeros(4)
    delays = []
    durations = []
    for f in sorted(root.glob("*.wav")):
        if f.name not in labels:
            continue
        x = decode_audio(str(f))
        durations.append(len(x) / 16000)
        start = time.perf_counter()
        result = norm(engine.recognize(x, cfg))
        delays.append((time.perf_counter() - start) * 1000)
        ref = labels[f.name]
        stats += [
            distance(ref.split(), result.split()),
            len(ref.split()),
            distance(ref, result),
            len(ref),
        ]
    print(
        json.dumps(
            dict(
                model=sys.argv[1],
                reviews=engine.reviews,
                device=engine.device,
                profile=cfg["profile"],
                n=len(delays),
                seconds=sum(durations),
                warm=warm,
                wer=stats[0] / stats[1],
                cer=stats[2] / stats[3],
                p50_ms=np.median(delays),
                p95_ms=np.percentile(delays, 95),
                counts=stats.tolist(),
            ),
            indent=2,
        )
    )
