**English** · [Русский](performance.ru.md) · [Українська](performance.uk.md) · [Deutsch](performance.de.md) · [Português (Brasil)](performance.pt-BR.md) · [Español](performance.es.md)

# 3.0.3 · Time from shortcut release to insertion

22 December 2026. Median of three warm runs per configuration on one Windows PC (Ryzen 7 7700, RTX 3060). Real local recognition and two test fields, simulated microphone, focus switch and hotkeys. The same synthetic clip was used for both versions per model. Hardware and speech affect results.

| Model | 3.0.2 (ms) | 3.0.3 (ms) |
|---|---:|---:|
| Whisper Tiny · CPU | 514 | 403 |
| Whisper Small · CPU | 2646 | 1622 |
| Whisper Turbo · CPU | 9012 | 4595 |
| Whisper Turbo · CUDA | 1023 | 729 |
| GigaAM v4 · CPU | 218 | 233 |

## Earlier test · 2.6.0 · local speech recognition

18 December 2026. Windows x64, Ryzen 7 7700, 16 logical processors. GigaAM v4 on CPU, Balanced profile. The ten shortest clips from 92 local FLEURS ru_ru test samples were used. Each clip ran in a new worker with a warm-up, one initial decode and three repeats of the same audio. The Windows file cache was not cleared.

| Metric | p50 | p95 |
|---|---:|---:|
| Clip duration | 6.48 s | 7.15 s |
| Startup and warm-up | 1,117 ms | 1,243 ms |
| First decode | 142 ms | 154 ms |
| Warm decode, 30 samples | 134 ms | 144 ms |
| Worker memory after repeats | 400 MiB | 402 MiB |
| CPU during continuous decoding | 21.89% | 24.86% |

psutil measured the final working set and average CPU use across three repeats, normalized to 16 threads. These figures exclude peak usage, idle time, UI, microphone recording and text insertion.

The initial passes yielded 2.56% word error rate and 0.52% character error rate using Levenshtein distance after normalizing case, punctuation and Russian ё. This small, short-clip sample cannot predict accuracy for general dictation.

[Raw measurements without audio or transcripts](measurements.json)

[Back to SayGoose](../README.md)
