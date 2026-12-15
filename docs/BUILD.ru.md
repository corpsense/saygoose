[English](BUILD.md) · **Русский**

# Сборка Flow для Windows x64

Для сборки нужны Python 3.12 x64 и компилятор C# из .NET Framework 4.x по пути `%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`. Команды выполняются в PowerShell из корня репозитория.

```powershell
py -3.12 installer\build.py
Get-FileHash download\FlowSetup.exe -Algorithm SHA256
```

Сборка перезаписывает `download\FlowSetup.exe`. При публикации новой версии обновите SHA-256 в README.md и README.ru.md. Повторные сборки могут отличаться метками времени.

## Что входит в пакет

- [build.py](../installer/build.py) компилирует [загрузчик приложения](../installer/Launcher.cs), берёт файлы из явного списка в `app/` и встраивает архив в [установщик](../installer/Setup.cs).
- Установщик проверяет SHA-256 встраиваемого Python. [bootstrap.py](../installer/bootstrap.py) получает готовые пакеты из [wheels.json](../installer/wheels.json), сверяет их SHA-256 и запускает локальную установку через pip без обращения к индексу.
- Для GigaAM используются фиксированная ревизия модели и контрольные суммы. При обычной установке приложение размещается в `%LOCALAPPDATA%\Programs\FlowVoice`, а настройки и модели остаются в отдельной папке `%LOCALAPPDATA%\FlowVoice`. Перед переустановкой выйдите из приложения через трей. Старая папка программы при обновлении сохраняется рядом с новой с суффиксом `-previous`.

## Проверка

Для проверки базового пакета с загрузкой компонентов и модели используйте временную установку. Она не добавляет ярлык и не меняет автозапуск. Успешный код выхода равен нулю.

```powershell
$check = Start-Process -FilePath .\download\FlowSetup.exe -ArgumentList '--verify' -WindowStyle Hidden -Wait -PassThru
$check.ExitCode
```

Для запуска тестов исходников после установки Flow используйте его локальный интерпретатор с готовыми библиотеками.

```powershell
$python = "$env:LOCALAPPDATA\Programs\FlowVoice\.tools\py\python.exe"
& $python -B -c "import sys,unittest; sys.path[:0]=['app','tests']; unittest.main(module=None,argv=['tests','test_flow','test_updates'])"
```

Для ручной проверки откройте «Пробную диктовку», затем проверьте удержание, двойное нажатие, отмену и вставку в Блокнот. С отключённой сетью повторите проверку, выбрав уже загруженную локальную модель.

## Канал обновлений

Установленные сборки читают [подписанный список файлов](../app/release.json) из GitHub. Базовый загрузчик [channel.py](../app/channel.py) проверяет подпись Ed25519 и SHA-256 файлов. Для изменения загрузчика, ключа, набора модулей или зависимостей требуется новая установка. При создании собственного дистрибутива задайте отдельный адрес канала и открытый ключ. Закрытый ключ храните за пределами репозитория.

[Вернуться к описанию](../README.ru.md)
