**English** · [Русский](COMPONENTS.ru.md) · [Українська](COMPONENTS.uk.md) · [Deutsch](COMPONENTS.de.md) · [Português (Brasil)](COMPONENTS.pt-BR.md) · [Español](COMPONENTS.es.md)

# Third-party components

## Included in the repository

[Inter](https://github.com/rsms/inter) is distributed under the [SIL Open Font License 1.1](../app/Inter-OFL.txt). Setup installs the license alongside the font.

## Downloaded during installation

| Component | Purpose |
| --- | --- |
| [CPython 3.12.10](https://www.python.org/downloads/release/python-31210/) | Embedded runtime for Windows x64 |
| [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/) and [Shiboken6](https://pypi.org/project/shiboken6/) | Qt user interface |
| [Whisper Turbo](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo/tree/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf) | High accuracy by default |
| [Whisper Tiny](https://huggingface.co/Systran/faster-whisper-tiny/tree/d90ca5fe260221311c53c58e660288d3deb8d356) | Fast mode |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) and [onnx-asr](https://github.com/istupakov/onnx-asr) | GigaAM inference |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and [CTranslate2](https://github.com/OpenNMT/CTranslate2) | Whisper inference |

See [wheels.json](../installer/wheels.json) for exact filenames, sources and checksums. Setup downloads NVIDIA packages only when you select CUDA. Refer to each distribution for its license terms.

## Optional models

The **Transcription** settings page downloads converted [Whisper](https://github.com/openai/whisper) models from Hugging Face.

- [GigaAM v4 ONNX](https://huggingface.co/istupakov/gigaam-v4-onnx/tree/fd46e027c4be9f94f56d2aa53443aacf7dad340d) · Russian speech, includes LICENSE.txt
- [Small](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120)
- [Large v3](https://huggingface.co/Systran/faster-whisper-large-v3)

[Back to SayGoose](../README.md)
