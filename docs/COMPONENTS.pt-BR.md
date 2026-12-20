[English](COMPONENTS.md) · [Русский](COMPONENTS.ru.md) · [Українська](COMPONENTS.uk.md) · [Deutsch](COMPONENTS.de.md) · **Português (Brasil)** · [Español](COMPONENTS.es.md)

# Componentes de terceiros

## Incluídos no repositório

A fonte [Inter](https://github.com/rsms/inter) é distribuída sob a licença [SIL Open Font License 1.1](../app/Inter-OFL.txt). O instalador inclui a licença junto à fonte.

## Baixados durante a instalação

| Componente | Função |
| --- | --- |
| [CPython 3.12.10](https://www.python.org/downloads/release/python-31210/) | Ambiente de execução integrado para Windows x64 |
| [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/) e [Shiboken6](https://pypi.org/project/shiboken6/) | Interface Qt |
| [Whisper Turbo](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo/tree/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf) | Alta precisão por padrão |
| [Whisper Tiny](https://huggingface.co/Systran/faster-whisper-tiny/tree/d90ca5fe260221311c53c58e660288d3deb8d356) | Modo rápido |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) e [onnx-asr](https://github.com/istupakov/onnx-asr) | Inferência do GigaAM |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) e [CTranslate2](https://github.com/OpenNMT/CTranslate2) | Inferência do Whisper |

Consulte [wheels.json](../installer/wheels.json) para ver nomes exatos dos arquivos, fontes e somas de verificação. Os pacotes NVIDIA só são baixados se você selecionar CUDA. Consulte a licença de cada distribuição.

## Modelos opcionais

A página **Transcription** permite baixar modelos [Whisper](https://github.com/openai/whisper) convertidos do Hugging Face.

- [GigaAM v4 ONNX](https://huggingface.co/istupakov/gigaam-v4-onnx/tree/fd46e027c4be9f94f56d2aa53443aacf7dad340d) · fala em russo, inclui LICENSE.txt
- [Small](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120)
- [Large v3](https://huggingface.co/Systran/faster-whisper-large-v3)

[Voltar ao SayGoose](../README.pt-BR.md)
