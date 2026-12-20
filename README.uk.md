<p align="center">
  <a href="README.md" title="English"><img src="docs/images/language-en.svg" width="86" alt="English"></a>
  <a href="README.ru.md" title="Русский"><img src="docs/images/language-ru.svg" width="92" alt="Русский"></a>
  <a href="README.uk.md" title="Українська"><img src="docs/images/language-uk-active.svg" width="115" alt="Українська"></a>
  <a href="README.de.md" title="Deutsch"><img src="docs/images/language-de.svg" width="84" alt="Deutsch"></a>
  <a href="README.pt-BR.md" title="Português (Brasil)"><img src="docs/images/language-pt-BR.svg" width="140" alt="Português (Brasil)"></a>
  <a href="README.es.md" title="Español"><img src="docs/images/language-es.svg" width="84" alt="Español"></a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/saygoose/dark.png">
  <img src="docs/images/saygoose/light.png" width="100%" alt="SayGoose. Your voice, in writing.">
</picture>

# SayGoose

<h3 align="center">Безкоштовне голосове введення для Windows із відкритим кодом</h3>

<p align="center">
  Почніть говорити, перейдіть до потрібного вікна й відпустіть клавіші.<br>SayGoose розпізнає мовлення на вашому комп’ютері та вставить текст у позицію курсора.
</p>

<a href="https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe"><img width="218" src="docs/images/saygoose/download.png" alt="SayGoose 3.0.1 для Windows"></a>

[SayGoose 3.0.1 · Windows 10 / 11 x64 · 2.10 MiB](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) · [saygoose.com](https://saygoose.com) · [MIT](LICENSE)

<p align="center">
  <a href="#migration">Оновлення</a> &nbsp; · &nbsp;
  <a href="#start">Перші кроки</a> &nbsp; · &nbsp;
  <a href="#keys">Гарячі клавіші</a> &nbsp; · &nbsp;
  <a href="#models">Моделі</a> &nbsp; · &nbsp;
  <a href="#privacy">Приватність</a> &nbsp; · &nbsp;
  <a href="docs/BUILD.uk.md">Збирання з вихідного коду</a>
</p>

[![Пробне диктування із синтезованим голосом і локальним розпізнаванням.](docs/media/SayGoose.gif)](docs/media/SayGoose.mp4)

Пробне диктування із синтезованим голосом і локальним розпізнаванням. [MP4 · 9 s](docs/media/SayGoose.mp4)

[Порівняння програм](docs/choose.uk.md) · [Тести швидкодії](docs/performance.uk.md) · [Для преси](docs/press/README.uk.md) · [Відгуки й повідомлення про помилки](https://github.com/corpsense/saygoose/issues/new/choose)

<a id="migration"></a>

## Як оновити програму

У версії 2.10.0 відкрийте **Settings → Updates → Check now**. Налаштування, історія, гарячі клавіші, словник, заготовки й моделі збережуться. Щоб оновити ярлик Windows, вийдіть із програми через трей і встановіть SayGoose поверх поточної версії. Виберіть наявну модель та не вмикайте застосування режиму до поточних налаштувань.

Інсталятор для Windows не має підпису Authenticode. Програма перевіряє підпис маніфесту оновлень.

[SayGooseSetup.exe](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) · [SHA256SUMS.txt](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SHA256SUMS.txt) · [SayGoose-press.zip](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGoose-press.zip)

<a id="start"></a>

## Перше диктування

![Setup · Windows](docs/images/saygoose/setup.png)

1. [Завантажте SayGooseSetup.exe](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe). Залиште **High accuracy** з Whisper Turbo (близько 1,83 ГБ) або виберіть **Fast** з Tiny для слабшого комп’ютера (близько 283 МБ). Натисніть **Install**.
2. Натисніть **Open SayGoose**, потім **Try dictating**. Тепер можна диктувати офлайн. SayGoose автоматично визначає мову.
3. Відкрийте Блокнот, затисніть <kbd>Ctrl</kbd> + <kbd>Win</kbd>, промовте речення й відпустіть клавіші. SayGoose вставить текст, і ви зможете перевірити його перед надсиланням.

Якщо розпізнавання на процесорі триває надто довго, спробуйте **Fast**. Якщо немає звуку, виберіть мікрофон у **Settings → Audio** та запустіть перевірку.

Інсталятор завантажує одну модель і компоненти з Python.org, PyPI та Hugging Face. CUDA пришвидшує розпізнавання на сумісних відеокартах NVIDIA, але потребує ще близько 1,5 ГБ. Якщо сумніваєтеся, не вмикайте її. Обидва режими працюють офлайн на процесорі.

Інтерфейс доступний англійською та російською. Щоб перейти на російську, виберіть **Русский** під час встановлення або в **Settings → General → Interface language** й збережіть зміни. Для диктування лише англійською виберіть **Settings → Dictation → Spoken language → English**.

<details>
<summary>Перевірка інсталятора за SHA-256</summary>

Інсталятор не має цифрового підпису. Відкрийте PowerShell у папці завантажень і виконайте команду

```powershell
Get-FileHash .\SayGooseSetup.exe -Algorithm SHA256
```

Очікувана контрольна сума SHA-256 для версії 3.0.1

```text
2F23AC628D1048B7AEAB0E10446A4A5106C19F95A8154692F2390B10F63AB897
```

Якщо сума не збігається, не запускайте файл. Завантажте його ще раз із цього репозиторію.

</details>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/dark-en.png">
  <img src="docs/images/light-en.png" alt="Головне вікно SayGoose з Whisper Turbo на процесорі" width="100%">
</picture>

<a id="keys"></a>

## Гарячі клавіші для коротких відповідей і довгих нотаток

| Дія | Типові клавіші |
| :--- | :--- |
| Продиктувати коротку фразу | Затисніть <kbd>Ctrl</kbd> + <kbd>Win</kbd> і відпустіть, коли закінчите |
| Диктувати без утримування клавіш | Швидко натисніть <kbd>Ctrl</kbd> + <kbd>Win</kbd> двічі, а наприкінці ще раз |
| Почати або зупинити запис однією клавішею | <kbd>F9</kbd> |
| Скасувати запис | <kbd>Esc</kbd> |
| Знову вставити останній результат | <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> |

<p align="center">
  <img src="docs/images/hands-free.png" width="264" alt="Індикатор запису без утримування клавіш із таймером і підказкою">
</p>

**Виберіть поле наприкінці.** Почніть диктувати, читаючи лист, перейдіть до чату, клацніть у полі повідомлення й зупиніть запис. Якщо поле не вибрано, клацніть у ньому протягом 30 секунд після появи підказки. Для скасування натисніть <kbd>Esc</kbd>. Якщо історію ввімкнено, текст залишиться в **History**.

## Диктування в терміналі

У **Windows Terminal** або **класичній консолі Windows** активуйте область введення перед зупинкою запису. SayGoose введе один рядок без натискання Enter і без зміни буфера обміну. Перевірте команду перед виконанням.

У терміналі переноси рядків, табуляції та керівні символи замінюються пробілами. Історія зберігає вихідне форматування. Не диктуйте секретних даних. Windows може сприймати запит пароля як звичайне поле введення.

## Що нового у версії 3.0.1

Пробна фраза не потрапляє в історію чи іншу програму, навіть якщо клавішею Tab вибрати кнопку. Для перевірки файлів інсталятор використовує коротший тимчасовий шлях.

## Що нового у версії 3.0.0

- Налаштування й моделі збережено.
- Гусак рухає дзьобом під час мовлення. Анімацію можна вимкнути, а гусака приховати.

![SayGoose · Widget](docs/images/widget-en.png)

## Налаштуйте SayGoose під себе

| [Загальні налаштування](docs/images/general-en.png) | [Гарячі клавіші](docs/images/keys-en.png) |
| :---: | :---: |
| <img src="docs/images/general-en.png" alt="Автозапуск, трей, мова й тема"> | <img src="docs/images/keys-en.png" alt="Налаштування гарячих клавіш"> |

- **Гарячі клавіші.** Клацніть у полі, натисніть потрібні клавіші, відпустіть їх і збережіть зміни.
- **Звук.** Типово SayGoose знижує фонову гучність на 50% під час запису та відновлює її після зупинки.
- **Словник і шаблони.** Додайте поширені імена й терміни. Призначте коротку голосову фразу для довшої відповіді.
- **Робота у фоні.** Запускайте SayGoose під час входу в систему й залишайте в треї. Режим енергозбереження зменшує споживання ресурсів у простої.
- **Вигляд.** Виберіть [світлу](docs/images/light-en.png), [темну](docs/images/dark-en.png) або системну тему.

<a id="models"></a>

## Диктування англійською та російською

Whisper зберігає мову кожної фрази. У **Settings → Dictation** виберіть **Auto · no translation** і залиште **Detect language after pauses** увімкненим. Змінюючи мову в одному записі, робіть паузи трохи довші за секунду. Зміну посеред речення виявити складніше.

Під час оновлення з 2.0.1 або ранішої версії старий вибір російської мови один раз змінюється на Auto. Щоб зафіксувати мову, знову виберіть англійську або російську й збережіть зміни.

<details>
<summary>Показати налаштування Whisper</summary>

![Автоматичне визначення мови у Whisper](docs/images/transcription-en.png)

</details>

## Вибір моделі

| Модель | Призначення | Доступність |
| :--- | :--- | :--- |
| **Whisper Tiny** | Швидша, але менш точна при зміні мов | Fast · 78 МБ |
| **Whisper Small** | Диктування різними мовами | Додатково · 486 МБ |
| **GigaAM v4** | Диктування російською на процесорі | Окреме завантаження |
| **Whisper Turbo** | Багатомовне диктування | High accuracy · за замовчуванням · 1,62 ГБ |
| **Whisper Large v3** | Для потужніших ПК | Додатково · 3,09 ГБ |

У **Settings → Dictation** виберіть локальну модель і натисніть **Download**. Після завантаження кожна модель працює офлайн. Для прискорення Whisper на сумісній NVIDIA виберіть CUDA під час встановлення. Це ще близько 1,5 ГБ.

## Автоматичні оновлення

**Користуєтеся 2.0.3 або ранішою версією?** Вийдіть із програми через трей і один раз [установіть 3.0.1](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe), щоб увімкнути автоматичні оновлення.

Від 2.0.4 встановлена програма перевіряє GitHub під час запуску й раз на день. SayGoose перевіряє підписаний список файлів і завантажує у фоні лише змінені файли програми. Записи, тексти та словник не надсилаються. Локальне диктування працює офлайн.

Коли оновлення готове, виберіть **Quit** у треї. Закриття вікна може залишити SayGoose у фоні. Наступного разу запуститься нова версія з вашими налаштуваннями, історією, словником і моделями.

У **Settings → Updates** вимкніть **Install on quit**, щоб отримувати лише сповіщення. **Check automatically** керує фоновими перевірками. **Check now** доступна завжди.

<details>
<summary>Показати налаштування оновлень</summary>

![Параметри оновлення SayGoose](docs/images/update-en.png)

</details>

<a id="privacy"></a>

## Приватність і локальне зберігання

Типово ввімкнено **Local only**. SayGoose зберігає історію текстів 30 днів і не зберігає аудіо. Обидва параметри можна змінити в **Settings → Privacy**. Моделі й дані користувача зберігаються на цьому комп’ютері.

Хмарне розпізнавання й редагування необов’язкові. Якщо ввімкнути їх і вказати власний ключ API OpenAI, SayGoose надсилатиме відповідне аудіо чи текст до OpenAI. Ключ зберігає диспетчер облікових даних Windows.

<details>
<summary>Що робити, якщо текст не з’явився?</summary>

Перевірте **History** й переконайтеся, що поле можна редагувати. SayGoose обмежує вставлення в поля паролів і непідтримувані елементи. Поки видно підказку, клацніть у потрібному полі. Після її зникнення повторіть останнє диктування клавішами <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd>.

</details>

---

[Завантажити для Windows](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) · [Збирання з вихідного коду](docs/BUILD.uk.md) · [Сторонні компоненти](docs/COMPONENTS.uk.md) · [Повідомити про помилку](https://github.com/corpsense/saygoose/issues) · [English](README.md)

[Попередні версії](https://github.com/corpsense/saygoose/releases)
