[English](COMPONENTS.md) · [Русский](COMPONENTS.ru.md) · [Українська](COMPONENTS.uk.md) · [Deutsch](COMPONENTS.de.md) · [Português (Brasil)](COMPONENTS.pt-BR.md) · **Español**

# Componentes de terceros

## Incluidos en el repositorio

La fuente [Inter](https://github.com/rsms/inter) se distribuye bajo la licencia [SIL Open Font License 1.1](../app/Inter-OFL.txt). El instalador incluye la licencia junto con la fuente.

## Descargados durante la instalación

| Componente | Función |
| --- | --- |
| [CPython 3.12.10](https://www.python.org/downloads/release/python-31210/) | Entorno de ejecución integrado para Windows x64 |
| [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/) y [Shiboken6](https://pypi.org/project/shiboken6/) | Interfaz Qt |
| [Whisper Turbo](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo/tree/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf) | Alta precisión por defecto |
| [Whisper Tiny](https://huggingface.co/Systran/faster-whisper-tiny/tree/d90ca5fe260221311c53c58e660288d3deb8d356) | Modo rápido |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) y [onnx-asr](https://github.com/istupakov/onnx-asr) | Inferencia de GigaAM |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) y [CTranslate2](https://github.com/OpenNMT/CTranslate2) | Inferencia de Whisper |

En [wheels.json](../installer/wheels.json) se indican los nombres exactos de los archivos, fuentes y sumas de verificación. Solo se descargan paquetes NVIDIA si eliges CUDA. Consulta la licencia de cada distribución.

## Modelos opcionales

La página **Transcription** permite descargar modelos [Whisper](https://github.com/openai/whisper) convertidos desde Hugging Face.

- [GigaAM v4 ONNX](https://huggingface.co/istupakov/gigaam-v4-onnx/tree/fd46e027c4be9f94f56d2aa53443aacf7dad340d) · voz en ruso, incluye LICENSE.txt
- [Small](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120)
- [Large v3](https://huggingface.co/Systran/faster-whisper-large-v3)

[Volver a SayGoose](../README.es.md)
