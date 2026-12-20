[English](COMPONENTS.md) · [Русский](COMPONENTS.ru.md) · [Українська](COMPONENTS.uk.md) · **Deutsch** · [Português (Brasil)](COMPONENTS.pt-BR.md) · [Español](COMPONENTS.es.md)

# Drittanbieterkomponenten

## Im Repository enthalten

[Inter](https://github.com/rsms/inter) steht unter der [SIL Open Font License 1.1](../app/Inter-OFL.txt). Das Setup installiert die Lizenz zusammen mit der Schrift.

## Downloads während der Installation

| Komponente | Zweck |
| --- | --- |
| [CPython 3.12.10](https://www.python.org/downloads/release/python-31210/) | Eingebettete Laufzeitumgebung für Windows x64 |
| [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/) und [Shiboken6](https://pypi.org/project/shiboken6/) | Qt-Oberfläche |
| [Whisper Turbo](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo/tree/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf) | Hohe Genauigkeit als Standard |
| [Whisper Tiny](https://huggingface.co/Systran/faster-whisper-tiny/tree/d90ca5fe260221311c53c58e660288d3deb8d356) | Schneller Modus |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) und [onnx-asr](https://github.com/istupakov/onnx-asr) | GigaAM-Inferenz |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) und [CTranslate2](https://github.com/OpenNMT/CTranslate2) | Whisper-Inferenz |

Dateinamen, Quellen und Prüfsummen stehen in [wheels.json](../installer/wheels.json). NVIDIA-Pakete werden nur bei Auswahl von CUDA geladen. Lizenzbedingungen findest du in der jeweiligen Distribution.

## Optionale Modelle

Unter **Transcription** kannst du konvertierte [Whisper](https://github.com/openai/whisper)-Modelle von Hugging Face herunterladen.

- [GigaAM v4 ONNX](https://huggingface.co/istupakov/gigaam-v4-onnx/tree/fd46e027c4be9f94f56d2aa53443aacf7dad340d) · Russisch, enthält LICENSE.txt
- [Small](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120)
- [Large v3](https://huggingface.co/Systran/faster-whisper-large-v3)

[Zurück zu SayGoose](../README.de.md)
