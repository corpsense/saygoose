<p align="center">
  <a href="README.md" title="Read in English"><img src="docs/images/language-ru.svg" width="216" alt="Read in English · Русский"></a>
</p>

<p align="center">
  <img src="docs/images/flow.svg" width="100%" alt="Flow">
</p>

<h3 align="center">Бесплатный голосовой ввод для Windows с открытым кодом</h3>

<p align="center">
  Начните говорить, переключитесь в нужное окно и отпустите клавиши.<br>Flow распознает речь на компьютере и вставит текст туда, где стоит курсор.
</p>

<p align="center">
  <a href="https://github.com/corpsense/whisper_local/raw/refs/heads/main/download/FlowSetup.exe"><img width="292" src="docs/images/download.svg" alt="Скачать Flow для Windows x64"></a>
</p>

<p align="center">
  <b>v2.0.1</b> &nbsp; · &nbsp; Windows 10 / 11 x64 &nbsp; · &nbsp; <a href="https://github.com/corpsense/whisper_local/raw/refs/heads/main/download/FlowSetup.exe">FlowSetup.exe</a> · 2 МБ &nbsp; · &nbsp; <a href="LICENSE">MIT</a><br>
  <sub>Интернет нужен для установки и загрузки моделей. Локальная диктовка работает офлайн, без аккаунта и API-ключа.</sub>
</p>

<p align="center">
  <a href="#start">Установка</a> &nbsp; · &nbsp;
  <a href="#keys">Горячие клавиши</a> &nbsp; · &nbsp;
  <a href="#models">Модели</a> &nbsp; · &nbsp;
  <a href="#privacy">Приватность</a> &nbsp; · &nbsp;
  <a href="docs/BUILD.ru.md">Сборка</a>
</p>

<p align="center">
  <a href="https://github.com/corpsense/whisper_local/raw/refs/heads/main/docs/media/Flow.mp4"><img src="docs/media/Flow-Preview.gif" width="100%" alt="Демонстрация Flow. Звуковая волна превращается в текст, затем появляются словарь и заготовки."></a>
  <br>
  <a href="https://github.com/corpsense/whisper_local/raw/refs/heads/main/docs/media/Flow.mp4"><b>Полное видео со звуком</b></a> &nbsp; · &nbsp; 30 секунд &nbsp; · &nbsp; 1080p60 &nbsp; · &nbsp; MP4 · 12 МБ
</p>

<a id="start"></a>

## Первая диктовка

1. [Скачайте установщик](https://github.com/corpsense/whisper_local/raw/refs/heads/main/download/FlowSetup.exe), откройте его и нажмите **Установить**. Базовая установка скачает ещё около 450 МБ с Python.org, PyPI и Hugging Face. Для русского языка достаточно процессора.
2. Запустите **Flow** из меню «Пуск». Нажмите **Пробная диктовка**, чтобы проверить микрофон и увидеть результат внутри приложения.
3. Откройте Блокнот. Удерживайте <kbd>Ctrl</kbd> + <kbd>Win</kbd>, произнесите фразу и отпустите клавиши. Проверьте текст перед отправкой. Flow сам не нажимает Enter.

Для английского и других языков выберите [многоязычную модель Whisper](#models). Чтобы изменить язык интерфейса, откройте **Настройки → Основные → Язык интерфейса**.

<details>
<summary>Проверить установщик по SHA-256</summary>

Установщик без цифровой подписи издателя. Из папки с загруженным файлом выполните в PowerShell

```powershell
Get-FileHash .\FlowSetup.exe -Algorithm SHA256
```

Контрольная сумма версии 2.0.1

```text
B49530C23C4B8FD30643B34957EDD0C72A71FA4C24CA3A03E940046EB2545ED7
```

Если сумма отличается, не запускайте файл. Скачайте его заново из этого репозитория.

</details>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/dark.png">
  <img src="docs/images/home.png" alt="Главное окно Flow с локальной моделью GigaAM v4 на процессоре" width="100%">
</picture>

<a id="keys"></a>

## Одна комбинация для коротких фраз и длинных заметок

| Действие | Клавиши по умолчанию |
| :--- | :--- |
| Продиктовать короткую фразу | Удерживайте <kbd>Ctrl</kbd> + <kbd>Win</kbd> и отпустите в конце |
| Говорить без удержания | Быстро нажмите <kbd>Ctrl</kbd> + <kbd>Win</kbd> дважды. Для завершения нажмите ещё раз |
| Включить или остановить запись одной клавишей | <kbd>F9</kbd> |
| Отменить запись | <kbd>Esc</kbd> |
| Вставить последний текст ещё раз | <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> |

<p align="center">
  <img src="docs/images/hands-free.png" width="264" alt="Индикатор записи без удержания с таймером и подсказкой Ctrl + Win">
</p>

**Поле можно выбрать в конце.** Например, начните диктовать ответ, пока читаете письмо. Переключитесь в чат, щёлкните по строке сообщения и остановите запись. Если при остановке подходящего поля нет, Flow пропустит вставку. При включённой истории текст останется в разделе «История».

## Настройте Flow под себя

| [Основные настройки](docs/images/settings0.png) | [Назначение клавиш](docs/images/settings4.png) |
| :---: | :---: |
| <img src="docs/images/settings0.png" alt="Автозапуск, трей, язык и тема"> | <img src="docs/images/settings4.png" alt="Настройка сочетаний клавиш"> |

- **Клавиши.** Щёлкните по назначению, нажмите желаемое сочетание и отпустите. Сохраните изменения.
- **Звук.** Во время записи Flow по умолчанию снижает громкость фоновых звуков на 50% и восстанавливает её после остановки.
- **Словарь и заготовки.** Добавьте имена и термины, которые часто диктуете. Назначьте короткую фразу для вставки готового ответа.
- **Фоновая работа.** Включите запуск при входе в Windows и оставьте приложение в трее. Для снижения нагрузки в простое выберите экономичный режим.
- **Оформление.** Выберите [светлую](docs/images/home.png), [тёмную](docs/images/dark.png) или системную тему.

<a id="models"></a>

## Какую модель выбрать

| Модель | Для каких задач | Установка |
| :--- | :--- | :--- |
| **GigaAM v4** | Русская речь на CPU | Загружается при установке Flow |
| **Whisper Tiny / Small** | Диктовка на разных языках при ограниченных ресурсах | По желанию |
| **Whisper Turbo / Large v3** | Многоязычные записи на более мощном компьютере | По желанию |

Для Whisper откройте **Настройки → Распознавание**, выберите локальную модель и нажмите **Загрузить**. После загрузки она доступна без сети. Для ускорения Whisper на совместимой видеокарте NVIDIA отметьте CUDA при установке. Этот пункт увеличит объём загрузки примерно на 1,5 ГБ.

<a id="privacy"></a>

## Что остаётся на компьютере

По умолчанию включена **только локальная обработка**. История текста хранится 30 дней, сохранение аудио выключено. Эти параметры можно изменить в разделе **Настройки → Приватность**. Данные и модели находятся в `%LOCALAPPDATA%\FlowVoice`.

Для облачного распознавания или редактирования через OpenAI нужно разрешить облачную обработку и добавить свой ключ. Соответствующее аудио или текст тогда передаются в OpenAI. Ключ хранится в диспетчере учётных данных Windows.

<details>
<summary>Если текст не появился в поле</summary>

Проверьте «Историю». Убедитесь, что выбранное поле доступно для редактирования. Вставка в пароли и неподдерживаемые поля ограничена. Если фокус ушёл в другое окно во время распознавания, снова выберите поле и нажмите <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd>.

</details>

---

[Скачать для Windows](https://github.com/corpsense/whisper_local/raw/refs/heads/main/download/FlowSetup.exe) · [Собрать из исходников](docs/BUILD.ru.md) · [Сторонние компоненты](docs/COMPONENTS.ru.md) · [Сообщить об ошибке](https://github.com/corpsense/whisper_local/issues) · [English](README.md)
