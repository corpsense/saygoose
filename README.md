<p align="center">
  <a href="README.md" title="English"><img src="docs/images/language-en-active.svg" width="86" alt="English"></a>
  <a href="README.ru.md" title="Русский"><img src="docs/images/language-ru.svg" width="92" alt="Русский"></a>
  <a href="README.uk.md" title="Українська"><img src="docs/images/language-uk.svg" width="115" alt="Українська"></a>
  <a href="README.de.md" title="Deutsch"><img src="docs/images/language-de.svg" width="84" alt="Deutsch"></a>
  <a href="README.pt-BR.md" title="Português (Brasil)"><img src="docs/images/language-pt-BR.svg" width="140" alt="Português (Brasil)"></a>
  <a href="README.es.md" title="Español"><img src="docs/images/language-es.svg" width="84" alt="Español"></a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/saygoose/dark.png">
  <img src="docs/images/saygoose/light.png" width="100%" alt="SayGoose. Your voice, in writing.">
</picture>

# SayGoose

**Offline voice typing for Windows.** Hold a shortcut, speak, then release to paste your words at the cursor. Switch windows while you talk. Review the text before sending.

<a href="https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe"><img width="218" src="docs/images/saygoose/download.png" alt="Download SayGoose 3.0.1 for Windows"></a>

[SayGoose 3.0.1 · Windows 10 / 11 x64 · 2.10 MiB](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) · [saygoose.com](https://saygoose.com) · [MIT](LICENSE)

<p align="center">
  <a href="#migration">Update an existing installation</a> &nbsp; · &nbsp;
  <a href="#start">Get started</a> &nbsp; · &nbsp;
  <a href="#keys">Shortcuts</a> &nbsp; · &nbsp;
  <a href="#models">Models</a> &nbsp; · &nbsp;
  <a href="#privacy">Privacy</a> &nbsp; · &nbsp;
  <a href="docs/BUILD.md">Build from source</a>
</p>

[![Practice session with synthetic speech. SayGoose recognises the audio on this PC and inserts the result.](docs/media/SayGoose.gif)](docs/media/SayGoose.mp4)

Practice session with synthetic speech. SayGoose recognises the audio on this PC and inserts the result. [MP4 · 9 s](docs/media/SayGoose.mp4)

[Compare tools](docs/choose.md) · [Benchmarks](docs/performance.md) · [Press kit](docs/press/README.md) · [Feedback or bug report](https://github.com/corpsense/saygoose/issues/new/choose)

<a id="migration"></a>

## Upgrading to SayGoose

Already using version 2.10.0? Go to **Settings → Updates → Check now**. Install the update, or quit from the tray when prompted. Your settings, history, shortcuts, dictionary, snippets and downloaded models stay in place. To refresh the Windows shortcut and app name, quit the app and run the new installer over it. Choose the model you already have and leave **Apply this mode to my existing dictation settings** off.

The Windows installer has no Authenticode signature. The app verifies the signature on each update manifest.

[SayGooseSetup.exe](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) · [SHA256SUMS.txt](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SHA256SUMS.txt) · [SayGoose-press.zip](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGoose-press.zip)

<a id="start"></a>

## Your first dictation

![Setup · Windows](docs/images/saygoose/setup.png)

1. [Download SayGooseSetup.exe](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe). Keep **High accuracy** with Whisper Turbo (about 1.83 GB), or choose **Fast** with Tiny for a slower PC (about 283 MB). Click **Install**.
2. Click **Open SayGoose** and choose **Try dictating**. You can now dictate offline in English. SayGoose detects the spoken language automatically.
3. Open Notepad, hold <kbd>Ctrl</kbd> + <kbd>Win</kbd>, say a sentence and release the keys. SayGoose pastes the text and leaves it for you to review before sending.

If dictation is slow on your CPU, try **Fast**. If there is no sound, select your microphone in **Settings → Audio** and run the test.

Setup downloads one model and components from Python.org, PyPI and Hugging Face. CUDA speeds up recognition on compatible NVIDIA graphics cards and adds about 1.5 GB. Leave it off if unsure. Both modes work offline on your CPU after setup.

To switch the interface to Russian, choose **Русский** in Setup or go to **Settings → General → Interface language** and save. To lock dictation to English, choose **Settings → Dictation → Spoken language → English**.

<details>
<summary>Verify the installer with SHA-256</summary>

The installer is unsigned. Open PowerShell in your download folder and run

```powershell
Get-FileHash .\SayGooseSetup.exe -Algorithm SHA256
```

The expected SHA-256 digest for version 3.0.1 is

```text
2F23AC628D1048B7AEAB0E10446A4A5106C19F95A8154692F2390B10F63AB897
```

If the digest differs, do not run the file. Download a fresh copy from this repository.

</details>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/dark-en.png">
  <img src="docs/images/light-en.png" alt="SayGoose home screen with Whisper Turbo running on the CPU" width="100%">
</picture>

<a id="keys"></a>

## Shortcuts for quick replies and longer notes

| Action | Default shortcut |
| :--- | :--- |
| Dictate a short phrase | Hold <kbd>Ctrl</kbd> + <kbd>Win</kbd> and release when done |
| Dictate hands-free | Tap <kbd>Ctrl</kbd> + <kbd>Win</kbd> twice quickly, then once more to finish |
| Start or stop recording with one key | <kbd>F9</kbd> |
| Cancel recording | <kbd>Esc</kbd> |
| Paste the last result again | <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> |

<p align="center">
  <img src="docs/images/hands-free.png" width="264" alt="Hands-free recording indicator with timer and shortcut hint">
</p>

**Choose the field when you finish.** Start dictating while reading an email, switch to a chat, click the message field and stop recording. If there’s no field, click the one you want within 30 seconds of the prompt. Press <kbd>Esc</kbd> to cancel. With history enabled, you can still find the text in **History**.

## Dictate into a terminal

In **Windows Terminal** or the **classic Windows console**, focus the input pane before you stop recording. SayGoose types a single line without pressing Enter or changing the clipboard. Review the text before running a command.

Line breaks, tabs and control characters become spaces in the terminal. History keeps the original formatting. Avoid dictating secrets. Terminal password prompts can look like normal input to Windows.

## New in 3.0.1

Practice phrases stay out of history and other apps, even when Tab moves focus to a button. Setup now verifies files using a shorter temporary path.

## New in 3.0.0

- Your shortcuts, dictionary, models and history stay in place.
- The goose moves its beak with your voice. In **Settings → Widget**, turn off the motion or hide the goose.

![SayGoose · Widget](docs/images/widget-en.png)

## Make SayGoose your own

| [General settings](docs/images/general-en.png) | [Keyboard shortcuts](docs/images/keys-en.png) |
| :---: | :---: |
| <img src="docs/images/general-en.png" alt="Start at sign-in, tray behavior, language and theme"> | <img src="docs/images/keys-en.png" alt="Custom shortcut controls"> |

- **Shortcuts.** Click a shortcut field, press the keys you want, release them and save.
- **Audio.** By default, SayGoose lowers background audio by 50% while recording and restores the volume when you stop.
- **Dictionary and snippets.** Add names and terms you use often. Assign a short spoken phrase to a longer reply.
- **Background operation.** Start SayGoose at sign-in and keep it in the tray. Choose the energy-saving mode to reduce idle resource use.
- **Appearance.** Choose [light](docs/images/light-en.png), [dark](docs/images/dark-en.png) or the system theme.

<a id="models"></a>

## Dictate in English and Russian

Whisper keeps each phrase in the language you speak. In **Settings → Dictation**, select **Auto · no translation** and leave **Detect language after pauses** on. When switching languages in a single recording, pause for just over a second between phrases. A switch in the middle of a sentence can be harder to detect.

Upgrading from 2.0.1 or earlier changes the old Russian speech setting to Auto once. If you prefer to lock the language, choose English or Russian again and save.

<details>
<summary>Show Whisper settings</summary>

![Whisper automatic language detection](docs/images/transcription-en.png)

</details>

## Choose a model

| Model | Best for | Availability |
| :--- | :--- | :--- |
| **Whisper Tiny** | Faster but less accurate when mixing languages | Fast · 78 MB |
| **Whisper Small** | Dictation across languages | Optional · 486 MB |
| **GigaAM v4** | Russian dictation on CPU | Optional download |
| **Whisper Turbo** | Multilingual dictation | High accuracy · default · 1.62 GB |
| **Whisper Large v3** | For more powerful hardware | Optional · 3.09 GB |

Go to **Settings → Dictation**, choose a local model and click **Download**. Each model works offline once downloaded. To accelerate Whisper on a compatible NVIDIA GPU, select CUDA during setup. This adds about 1.5 GB to the download.

## Automatic updates

**Using 2.0.3 or earlier?** Quit the app from the tray, then [install 3.0.1](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) once to enable automatic updates.

Starting with 2.0.4, installed copies check GitHub at startup and once a day. SayGoose verifies a signed file list and downloads only changed application files in the background. Update checks send no recordings, transcripts or dictionary entries. Local dictation works offline.

When SayGoose says an update is ready, choose **Quit** from the tray menu. Closing the window may leave SayGoose running. The next launch uses the new version and keeps your settings, history, dictionary and models.

Under **Settings → Updates**, turn off **Install on quit** for notifications only. Turn off **Check automatically** to disable background checks. **Check now** is available any time.

<details>
<summary>Show update settings</summary>

![SayGoose update preferences](docs/images/update-en.png)

</details>

<a id="privacy"></a>

## Privacy and local storage

**Local only** is on by default. SayGoose keeps text history for 30 days and leaves audio storage off. You can change both in **Settings → Privacy**. Models and user data are stored on this PC.

Cloud transcription and editing are optional. If you enable cloud processing and supply your own OpenAI API key, SayGoose sends the relevant audio or text to OpenAI. Windows Credential Manager stores your key.

<details>
<summary>What if my text doesn't appear?</summary>

Check **History** and make sure the selected field is editable. SayGoose restricts pasting into password fields and unsupported controls. If the click prompt is visible, click in the intended field. Once the prompt disappears, you can repeat the last dictation with <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd>.

</details>

---

[Download for Windows](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) · [Build from source](docs/BUILD.md) · [Third-party components](docs/COMPONENTS.md) · [Report an issue](https://github.com/corpsense/saygoose/issues) · [Русский](README.ru.md)

[Earlier releases](https://github.com/corpsense/saygoose/releases)
