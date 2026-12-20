[English](COMPONENTS.md) · [Русский](COMPONENTS.ru.md) · **Українська** · [Deutsch](COMPONENTS.de.md) · [Português (Brasil)](COMPONENTS.pt-BR.md) · [Español](COMPONENTS.es.md)

# Сторонні компоненти

## У репозиторії

Шрифт [Inter](https://github.com/rsms/inter) поширюється за ліцензією [SIL Open Font License 1.1](../app/Inter-OFL.txt). Інсталятор встановлює її разом зі шрифтом.

## Завантажуються під час встановлення

| Компонент | Призначення |
| --- | --- |
| [CPython 3.12.10](https://www.python.org/downloads/release/python-31210/) | Вбудоване середовище для Windows x64 |
| [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/) і [Shiboken6](https://pypi.org/project/shiboken6/) | Інтерфейс Qt |
| [Whisper Turbo](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo/tree/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf) | Висока точність за замовчуванням |
| [Whisper Tiny](https://huggingface.co/Systran/faster-whisper-tiny/tree/d90ca5fe260221311c53c58e660288d3deb8d356) | Швидкий режим |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) і [onnx-asr](https://github.com/istupakov/onnx-asr) | Розпізнавання з GigaAM |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) і [CTranslate2](https://github.com/OpenNMT/CTranslate2) | Розпізнавання з Whisper |

Точні назви файлів, джерела й контрольні суми наведено в [wheels.json](../installer/wheels.json). Пакети NVIDIA завантажуються лише за вибору CUDA. Умови ліцензії дивіться в кожному дистрибутиві.

## Додаткові моделі

На сторінці **Transcription** можна завантажити перетворені моделі [Whisper](https://github.com/openai/whisper) з Hugging Face.

- [GigaAM v4 ONNX](https://huggingface.co/istupakov/gigaam-v4-onnx/tree/fd46e027c4be9f94f56d2aa53443aacf7dad340d) · російське мовлення, містить LICENSE.txt
- [Small](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120)
- [Large v3](https://huggingface.co/Systran/faster-whisper-large-v3)

[Повернутися до SayGoose](../README.uk.md)
