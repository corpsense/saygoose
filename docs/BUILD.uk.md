[English](BUILD.md) · [Русский](BUILD.ru.md) · **Українська** · [Deutsch](BUILD.de.md) · [Português (Brasil)](BUILD.pt-BR.md) · [Español](BUILD.es.md)

# Збирання SayGoose для Windows x64

Використовуйте 64-бітний Python 3.12 та компілятор C# з .NET Framework 4.x за шляхом `%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`. Виконайте в PowerShell із кореня репозиторію ці команди.

Обидві назви відповідають одному інсталятору без підпису Authenticode. Програма надалі перевіряє підпис маніфесту оновлень.

[SayGooseSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · [FlowSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/FlowSetup.exe) · [SHA256SUMS.txt](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SHA256SUMS.txt) · [SayGoose-press.zip](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGoose-press.zip)

```powershell
py -3.12 installer\build.py
Get-FileHash download\SayGooseSetup.exe, download\FlowSetup.exe -Algorithm SHA256
```

Збирання перезаписує `download\SayGooseSetup.exe`. Перед випуском оновіть SHA-256 у всіх мовних версіях README. Часові позначки збірок можуть різнитися.

## Як працює інсталятор

- [build.py](../installer/build.py) компілює [модуль запуску](../installer/Launcher.cs), збирає явно перелічені файли з `app/` і вбудовує архів в [інсталятор](../installer/Setup.cs).
- Інсталятор перевіряє SHA-256 вбудованого Python. [bootstrap.py](../installer/bootstrap.py) завантажує пакети з [wheels.json](../installer/wheels.json), перевіряє SHA-256 і за допомогою [runtime_layout.py](../installer/runtime_layout.py) розпаковує Qt Widgets, SVG, переклади й платформні модулі з пакета wheel зафіксованої версії PySide6. Решта бібліотек встановлюється офлайн із завантажених wheel. Тимчасовий каталог pip видаляється. Оновлюючи PySide6, перевірте структуру wheel і обидва інсталятори.
- SayGoose перевіряє всі файли моделі (п’ять для Whisper Turbo, чотири для Tiny) за фіксованою ревізією та SHA-256. Типова мова інсталятора — англійська. Вибір російської задає інтерфейс нового профілю. Програма встановлюється в `%LOCALAPPDATA%\Programs\FlowVoice`, налаштування й моделі зберігаються в `%LOCALAPPDATA%\FlowVoice`. Перед повторним встановленням вийдіть із SayGoose через трей. Попередня папка програми залишається поруч із суфіксом `-previous`.

## Перевірка

Запустіть базовий інсталятор у тимчасовому каталозі для перевірки завантаження компонентів і запуску моделі. Ярлики й автозапуск не змінюються. Код виходу 0 означає успіх.

```powershell
$check = Start-Process -FilePath .\download\SayGooseSetup.exe -ArgumentList '--verify' -WindowStyle Hidden -Wait -PassThru
$check.ExitCode
```

Від 2.3 команда також перевіряє видалення зі збереженням тимчасових даних. Для обох варіантів видалення скомпілюйте `installer/Maintenance.cs` і `tests/RemovalProbe.cs` разом через csc.exe й запустіть результат. Тест не змінює реєстр чи сховище облікових даних.

На CPU використовуйте `--verify` для High accuracy з Turbo та `--verify-fast` для Fast. Повторне встановлення застосовує профіль до наявних налаштувань лише за явною згодою.

Для NVIDIA передайте `--verify-gpu` і шлях до наявної папки Whisper Tiny. Перевірка завантажить бібліотеки CUDA в тимчасову установку й вимагатиме запуску Tiny на CUDA. Запустіть `tests/test_bootstrap.py` для перевірки відновлення після розриву локального HTTP-з’єднання та відхилення неправильної контрольної суми.

Після встановлення перевірте вихідний код за допомогою інтерпретатора та залежностей SayGoose.

```powershell
$python = "$env:LOCALAPPDATA\Programs\FlowVoice\.tools\py\python.exe"
& $python -B -c "import sys,unittest; sys.path[:0]=['app','tests']; unittest.main(module=None,argv=['tests','test_flow','test_updates','test_bootstrap','test_goose'])"
```

Для ручної перевірки відкрийте **Try dictating**. Перевірте утримування клавіш, подвійне натискання, скасування й вставлення в Блокнот. Від’єднайте мережу та повторіть із завантаженою локальною моделлю.

## Канал оновлень

Встановлена програма отримує з GitHub [підписаний список файлів](../app/release.json). Стабільний [модуль запуску](../app/channel.py) перевіряє підписи Ed25519 й SHA-256 файлів. Зміни модуля, ключа, набору файлів або залежностей потребують нового інсталятора. Для власного форку задайте URL каналу й відкритий ключ. Приватні ключі зберігайте поза репозиторієм.

[Повернутися до SayGoose](../README.uk.md)
