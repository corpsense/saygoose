<p align="center">
  <a href="README.md">English</a> &nbsp; <a href="README.ru.md">Русский</a> &nbsp; <strong>Українська</strong> &nbsp; <a href="README.de.md">Deutsch</a> &nbsp; <a href="README.pt-BR.md">Português</a> &nbsp; <a href="README.es.md">Español</a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/press/saygoose-dark.svg">
    <img src="docs/press/saygoose-light.svg" width="290" alt="SayGoose">
  </picture>
</p>

<h1 align="center">Безкоштовне диктування для Windows</h1>

<p align="center">
  Затисніть <kbd>Ctrl</kbd> + <kbd>Win</kbd>, скажіть фразу й відпустіть клавіші.<br>SayGoose розпізнає мовлення на вашому ПК й після встановлення працює офлайн.
</p>

<p align="center">
  <a href="https://github.com/corpsense/saygoose/releases/download/v3.0.4/SayGooseSetup.exe"><img src="docs/images/download-uk.svg" width="272" alt="Завантажити для Windows"></a>
</p>

<p align="center">
  Windows 10/11 x64 · <a href="https://github.com/corpsense/saygoose/releases/tag/v3.0.4">v3.0.4</a> · 2.15&nbsp;MiB<br>
  Інсталятор без підпису · <a href="#verify">SHA-256</a>
</p>

<p align="center">
  <a href="#start">Швидкий&nbsp;старт</a> &nbsp; <a href="#keys">Гарячі&nbsp;клавіші</a> &nbsp; <a href="#privacy">Приватність</a> &nbsp; <a href="#migration">Оновлення</a>
</p>

<p align="center">
  <a href="https://saygoose.com/">
    <picture>
      <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/saygoose/SayGoose-README-en.png">
      <img src="docs/images/saygoose/SayGoose-README-en.gif" alt="Утримуйте Ctrl + Win і диктуйте. Коли ви відпустите клавіші, текст з’явиться в нотатках." width="896">
    </picture>
  </a>
  <br>
  <sub>9&nbsp;с · Синтезоване мовлення та макет поля введення · <a href="docs/images/saygoose/SayGoose-README-en.png">Кадр&nbsp;без&nbsp;анімації</a></sub>
</p>

<a id="start"></a>

## Перше диктування

1. **Установіть SayGoose.** Для повільного ПК виберіть **Fast** (Tiny, близько 283 МБ), для вищої точності — **High accuracy** (Turbo, близько 1,83 ГБ).
2. **Перевірте мікрофон.** Відкрийте **Try dictating**, скажіть кілька слів і закрийте вікно проби.
3. **Відкрийте Блокнот.** Затисніть <kbd>Ctrl</kbd> + <kbd>Win</kbd>, промовте «Зустрінемося завтра о десятій» і відпустіть клавіші. SayGoose не натискає Enter за вас.

<a id="verify"></a>

<details>
<summary>Перевірка інсталятора за SHA-256</summary>

Інсталятор не має цифрового підпису видавця. Windows може показати попередження SmartScreen. [SHA256SUMS.txt](https://github.com/corpsense/saygoose/releases/download/v3.0.4/SHA256SUMS.txt)

Відкрийте PowerShell у папці завантажень і виконайте команду

```powershell
Get-FileHash .\SayGooseSetup.exe -Algorithm SHA256
```

Очікувана контрольна сума SHA-256 для версії 3.0.4

```text
1DBAD80E1846862CB11D83D31FDBCF1527D9E4E23925EDC0E1D0BBC313487C9D
```

Якщо сума не збігається, не запускайте файл. Завантажте його ще раз із цього репозиторію.

</details>

<details>
<summary>Установлення, мова й звук</summary>

Якщо розпізнавання на процесорі триває надто довго, спробуйте **Fast**. Якщо немає звуку, виберіть мікрофон у **Settings → Audio** та запустіть перевірку.

Інсталятор завантажує одну модель і компоненти з Python.org, PyPI та Hugging Face. CUDA пришвидшує розпізнавання на сумісних відеокартах NVIDIA, але потребує ще близько 1,2 ГБ. Якщо сумніваєтеся, не вмикайте її. Обидва режими працюють офлайн на процесорі.

Інтерфейс доступний англійською та російською. Щоб перейти на російську, виберіть **Русский** під час встановлення або в **Settings → General → Interface language** й збережіть зміни. Для диктування лише англійською виберіть **Settings → Dictation → Spoken language → English**.

</details>

<details>
<summary>Пробне диктування із синтезованим голосом · 9 с</summary>

[![Пробне диктування із синтезованим голосом](docs/media/SayGoose.gif)](docs/media/SayGoose.mp4)

[MP4](docs/media/SayGoose.mp4)

</details>

<a id="keys"></a>

## Гарячі клавіші

| Дія | Типові клавіші |
| :--- | :--- |
| Диктування | Утримуйте <kbd>Ctrl</kbd> + <kbd>Win</kbd> |
| Без утримання | Двічі <kbd>Ctrl</kbd> + <kbd>Win</kbd>, ще раз для зупинки |
| Старт і стоп | <kbd>F9</kbd> |
| Скасування | <kbd>Esc</kbd> |
| Вставити знову | <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> |

Виберіть поле до того, як відпустите клавіші. Якщо з’явиться підказка, клацніть у полі протягом 30 секунд. Для скасування натисніть <kbd>Esc</kbd>. Підказка працює, коли призначено клавішу скасування та вимкнено режим інкогніто.

<details>
<summary>Що робити, якщо текст не з’явився?</summary>

Перевірте **History** й переконайтеся, що поле можна редагувати. SayGoose обмежує вставлення в поля паролів і непідтримувані елементи. Поки видно підказку, клацніть у потрібному полі. Після її зникнення повторіть останнє диктування клавішами <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd>.

</details>

<details>
<summary>Диктування в терміналі</summary>

У **Windows Terminal** або **класичній консолі Windows** активуйте область введення перед зупинкою запису. SayGoose введе один рядок без натискання Enter і без зміни буфера обміну. Перевірте команду перед виконанням.

У терміналі переноси рядків, табуляції та керівні символи замінюються пробілами. Історія зберігає вихідне форматування. Не диктуйте секретних даних. Windows може сприймати запит пароля як звичайне поле введення.

</details>

<a id="privacy"></a>

## Приватність

Типово ввімкнено **Local only**. SayGoose зберігає історію текстів 30 днів і не зберігає аудіо. Обидва параметри можна змінити в **Settings → Privacy**. Моделі й дані користувача зберігаються на цьому комп’ютері.

Хмарне розпізнавання й редагування необов’язкові. Якщо ввімкнути їх і вказати власний ключ API OpenAI, SayGoose надсилатиме відповідне аудіо чи текст до OpenAI. Ключ зберігає диспетчер облікових даних Windows.

<a id="models"></a>

## Налаштування й вибір моделі

<details>
<summary>Вибір моделі</summary>

- **Whisper Tiny** — Швидша, але менш точна при зміні мов (Fast · 78 МБ)
- **Whisper Small** — Диктування різними мовами (Додатково · 486 МБ)
- **GigaAM v4** — Диктування російською на процесорі (Окреме завантаження)
- **Whisper Turbo** — Багатомовне диктування (High accuracy · за замовчуванням · 1,62 ГБ)
- **Whisper Large v3** — Для потужніших ПК (Додатково · 3,09 ГБ)

У **Settings → Dictation** виберіть локальну модель і натисніть **Download**. Після завантаження кожна модель працює офлайн. Для прискорення Whisper на сумісній NVIDIA виберіть CUDA під час встановлення. Це ще близько 1,2 ГБ.

</details>

<details>
<summary>Диктування англійською та російською</summary>

Whisper зберігає мову кожної фрази. У **Settings → Dictation** виберіть **Auto · no translation** і залиште **Detect language after pauses** увімкненим. Змінюючи мову в одному записі, робіть паузи трохи довші за секунду. Зміну посеред речення виявити складніше.

Під час оновлення з 2.0.1 або ранішої версії старий вибір російської мови один раз змінюється на Auto. Щоб зафіксувати мову, знову виберіть англійську або російську й збережіть зміни.

<details>
<summary>Показати налаштування Whisper</summary>

![Автоматичне визначення мови у Whisper](docs/images/transcription-en.png)

</details>

</details>

<details>
<summary>Налаштуйте SayGoose під себе</summary>

| [Загальні налаштування](docs/images/general-en.png) | [Гарячі клавіші](docs/images/keys-en.png) |
| :---: | :---: |
| <img src="docs/images/general-en.png" alt="Автозапуск, трей, мова й тема"> | <img src="docs/images/keys-en.png" alt="Налаштування гарячих клавіш"> |

- **Гарячі клавіші.** Клацніть у полі, натисніть потрібні клавіші, відпустіть їх і збережіть зміни.
- У розділі **Settings → Text → First letter of dictation** можна починати диктування з великої літери (типово) або з малої, щоб продовжити речення.
- **Звук.** Типово SayGoose знижує фонову гучність на 50% під час запису та відновлює її після зупинки.
- **Словник і шаблони.** Додайте поширені імена й терміни. Призначте коротку голосову фразу для довшої відповіді.
- **Робота у фоні.** Запускайте SayGoose під час входу в систему й залишайте в треї. Режим енергозбереження зменшує споживання ресурсів у простої.
- **Вигляд.** Виберіть [світлу](docs/images/light-en.png), [темну](docs/images/dark-en.png) або системну тему.

</details>

<a id="migration"></a>

## Оновлення

**Що нового у версії 3.0.4**<br>
Виправили вставлення тексту в чати браузера та класичну консоль Windows. Якщо поле не розпізнано, у вас є 30 секунд, щоб вибрати його клацанням. [Усі зміни](https://github.com/corpsense/saygoose/releases/tag/v3.0.4).

Якщо перевірка оновлень не спрацювала, вийдіть із SayGoose через трей і встановіть програму поверх поточної версії. Виберіть наявну модель і не застосовуйте режим до поточних налаштувань.

<details>
<summary>Автоматичні оновлення</summary>

**Користуєтеся 2.0.3 або ранішою версією?** Вийдіть із програми через трей і один раз установіть 3.0.4, щоб увімкнути автоматичні оновлення.

Від 2.0.4 встановлена програма перевіряє GitHub під час запуску й раз на день. SayGoose перевіряє підписаний список файлів і завантажує у фоні лише змінені файли програми. Записи, тексти та словник не надсилаються. Локальне диктування працює офлайн.

Коли оновлення готове, виберіть **Quit** у треї. Закриття вікна може залишити SayGoose у фоні. Наступного разу запуститься нова версія з вашими налаштуваннями, історією, словником і моделями.

У **Settings → Updates** вимкніть **Install on quit**, щоб отримувати лише сповіщення. **Check automatically** керує фоновими перевірками. **Check now** доступна завжди.

<details>
<summary>Показати налаштування оновлень</summary>

![Параметри оновлення SayGoose](docs/images/update-en.png)

</details>

</details>

<details>
<summary>Що нового у версії 3.0.0</summary>

- Налаштування й моделі збережено.
- Гусак рухає дзьобом під час мовлення. Анімацію можна вимкнути, а гусака приховати.

![SayGoose · Widget](docs/images/widget-en.png)

</details>

## Корисні посилання

[saygoose.com](https://saygoose.com/) · [Порівняння програм](docs/choose.uk.md) · [Тести швидкодії](docs/performance.uk.md) · [Відгуки й повідомлення про помилки](https://github.com/corpsense/saygoose/issues/new/choose)

[Збирання з вихідного коду](docs/BUILD.uk.md) · [Сторонні компоненти](docs/COMPONENTS.uk.md) · [MIT](LICENSE) · [Попередні версії](https://github.com/corpsense/saygoose/releases)

[Для преси](docs/press/README.uk.md) · [SayGoose-press.zip](https://github.com/corpsense/saygoose/releases/download/v3.0.4/SayGoose-press.zip)
