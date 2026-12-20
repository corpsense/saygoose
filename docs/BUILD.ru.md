[English](BUILD.md) · **Русский** · [Українська](BUILD.uk.md) · [Deutsch](BUILD.de.md) · [Português (Brasil)](BUILD.pt-BR.md) · [Español](BUILD.es.md)

# Сборка SayGoose для Windows x64

Для сборки нужны Python 3.12 x64 и компилятор C# из .NET Framework 4.x по пути `%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`. Команды выполняются в PowerShell из корня репозитория.

Оба имени установщика ведут к одному и тому же файлу без подписи Authenticode. Приложение по-прежнему проверяет подпись манифеста обновлений.

[SayGooseSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · [FlowSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/FlowSetup.exe) · [SHA256SUMS.txt](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SHA256SUMS.txt) · [SayGoose-press.zip](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGoose-press.zip)

```powershell
py -3.12 installer\build.py
Get-FileHash download\SayGooseSetup.exe, download\FlowSetup.exe -Algorithm SHA256
```

Сборка перезаписывает `download\SayGooseSetup.exe`. При публикации новой версии обновите SHA-256 во всех шести языковых версиях README. Повторные сборки могут отличаться метками времени.

## Что входит в пакет

- [build.py](../installer/build.py) компилирует [загрузчик приложения](../installer/Launcher.cs), берёт файлы из явного списка в `app/` и встраивает архив в [установщик](../installer/Setup.cs).
- Установщик проверяет SHA-256 встраиваемого Python. [bootstrap.py](../installer/bootstrap.py) получает готовые пакеты из [wheels.json](../installer/wheels.json), сверяет их SHA-256 и по правилам [runtime_layout.py](../installer/runtime_layout.py) распаковывает из зафиксированной версии PySide6 библиотеки Qt Widgets, SVG, переводы и системные плагины. Остальные библиотеки устанавливаются из скачанных пакетов. Временная папка pip удаляется. При смене версии PySide6 перепроверьте состав пакета и оба варианта установки.
- Для Whisper Turbo и Tiny закреплены ревизии и SHA-256 всех файлов (пять для Turbo, четыре для Tiny). Установщик открывается на английском. Выбор русского задаёт язык нового профиля. При обычной установке приложение размещается в `%LOCALAPPDATA%\Programs\FlowVoice`, а настройки и модели остаются в отдельной папке `%LOCALAPPDATA%\FlowVoice`. Перед переустановкой выйдите из приложения через трей. Старая папка программы при обновлении сохраняется рядом с новой с суффиксом `-previous`.

## Проверка

Для проверки базового пакета с загрузкой компонентов и модели используйте временную установку. Она не добавляет ярлык и не меняет автозапуск. Успешный код выхода равен нулю.

```powershell
$check = Start-Process -FilePath .\download\SayGooseSetup.exe -ArgumentList '--verify' -WindowStyle Hidden -Wait -PassThru
$check.ExitCode
```

В 2.3 команда также проверяет удаление тестовой установки с сохранением данных. Для теста обоих вариантов скомпилируйте `installer/Maintenance.cs` и `tests/RemovalProbe.cs` вместе с помощью csc.exe и запустите результат. Проверка не меняет реестр и хранилище ключей.

`--verify` проверяет режим «Высокая точность» с Turbo на CPU. `--verify-fast` проверяет быстрый режим на CPU. При переустановке режим применяется к существующему профилю только по явному выбору пользователя.

Для проверки на NVIDIA с уже установленной моделью Whisper Tiny передайте `--verify-gpu` и путь к папке модели. Проверка загрузит библиотеки CUDA во временную установку и завершится успешно только после запуска Tiny на CUDA. Тест `tests/test_bootstrap.py` проверяет докачку после разрыва локального HTTP-соединения и отказ при неверной сумме.

Для запуска тестов исходников после установки SayGoose используйте его локальный интерпретатор с готовыми библиотеками.

```powershell
$python = "$env:LOCALAPPDATA\Programs\FlowVoice\.tools\py\python.exe"
& $python -B -c "import sys,unittest; sys.path[:0]=['app','tests']; unittest.main(module=None,argv=['tests','test_flow','test_updates','test_bootstrap','test_goose'])"
```

Для ручной проверки откройте «Пробную диктовку», затем проверьте удержание, двойное нажатие, отмену и вставку в Блокнот. С отключённой сетью повторите проверку, выбрав уже загруженную локальную модель.

## Канал обновлений

Установленные сборки читают [подписанный список файлов](../app/release.json) из GitHub. Базовый загрузчик [channel.py](../app/channel.py) проверяет подпись Ed25519 и SHA-256 файлов. Для изменения загрузчика, ключа, набора модулей или зависимостей требуется новая установка. При создании собственного дистрибутива задайте отдельный адрес канала и открытый ключ. Закрытый ключ храните за пределами репозитория.

[Вернуться к описанию](../README.ru.md)
