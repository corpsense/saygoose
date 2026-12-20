[English](COMPONENTS.md) · **Русский** · [Українська](COMPONENTS.uk.md) · [Deutsch](COMPONENTS.de.md) · [Português (Brasil)](COMPONENTS.pt-BR.md) · [Español](COMPONENTS.es.md)

# Компоненты SayGoose

## В репозитории

Шрифт [Inter](https://github.com/rsms/inter) распространяется по [SIL Open Font License 1.1](../app/Inter-OFL.txt). Копия лицензии устанавливается вместе со шрифтом.

## Загрузка при установке

| Компонент | Назначение |
| --- | --- |
| [CPython 3.12.10](https://www.python.org/downloads/release/python-31210/) | Встроенная среда выполнения для Windows x64 |
| [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/) и [Shiboken6](https://pypi.org/project/shiboken6/) | Интерфейс на Qt |
| [Whisper Turbo](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo/tree/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf) | Высокая точность по умолчанию |
| [Whisper Tiny](https://huggingface.co/Systran/faster-whisper-tiny/tree/d90ca5fe260221311c53c58e660288d3deb8d356) | Быстрый режим |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) и [onnx-asr](https://github.com/istupakov/onnx-asr) | Выполнение GigaAM |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) и [CTranslate2](https://github.com/OpenNMT/CTranslate2) | Распознавание Whisper |

Точные имена файлов, источники и контрольные суммы библиотек приведены в [wheels.json](../installer/wheels.json). Пакеты NVIDIA для CUDA загружаются при выборе соответствующего пункта. Условия использования сторонних компонентов приведены в их дистрибутивах.

## Дополнительные модели

Загрузки из раздела «Распознавание» используют конвертированные модели [Whisper](https://github.com/openai/whisper) на Hugging Face.

- [GigaAM v4 ONNX](https://huggingface.co/istupakov/gigaam-v4-onnx/tree/fd46e027c4be9f94f56d2aa53443aacf7dad340d) · для русского языка, вместе с LICENSE.txt
- [Small](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120)
- [Large v3](https://huggingface.co/Systran/faster-whisper-large-v3)

[Вернуться к описанию](../README.ru.md)
