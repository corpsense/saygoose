**English** · [Русский](performance.ru.md) · [Українська](performance.uk.md) · [Deutsch](performance.de.md) · [Português (Brasil)](performance.pt-BR.md) · [Español](performance.es.md)

# Flow 2.6.0 · local speech recognition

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
