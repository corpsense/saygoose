<p align="center">
  <strong>English</strong> &nbsp; <a href="README.ru.md">Русский</a> &nbsp; <a href="README.uk.md">Українська</a> &nbsp; <a href="README.de.md">Deutsch</a> &nbsp; <a href="README.pt-BR.md">Português</a> &nbsp; <a href="README.es.md">Español</a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/press/saygoose-dark.svg">
    <img src="docs/press/saygoose-light.svg" width="290" alt="SayGoose">
  </picture>
</p>

<h1 align="center">Free voice typing for Windows</h1>

<p align="center">
  Hold <kbd>Ctrl</kbd> + <kbd>Win</kbd>, speak, then release to type at the cursor.<br>SayGoose runs on your PC and works offline after setup.
</p>

<p align="center">
  <a href="https://github.com/corpsense/saygoose/releases/download/v3.0.5/SayGooseSetup.exe"><img src="docs/images/download-en.svg" width="234" alt="Download for Windows"></a>
</p>

<p align="center">
  Windows 10/11 x64 · <a href="https://github.com/corpsense/saygoose/releases/tag/v3.0.5">v3.0.5</a> · 2.16&nbsp;MiB<br>
  Unsigned installer · <a href="#verify">SHA-256</a>
</p>

<p align="center">
  <a href="#start">Quick&nbsp;start</a> &nbsp; <a href="#keys">Shortcuts</a> &nbsp; <a href="#privacy">Privacy</a> &nbsp; <a href="#migration">Updates</a>
</p>

<p align="center">
  <a href="https://saygoose.com/">
    <picture>
      <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/saygoose/SayGoose-README-en.png">
      <img src="docs/images/saygoose/SayGoose-README-en.gif" alt="Hold Ctrl + Win and say “Let’s meet by the lake tomorrow.” Release the keys to insert the sentence in Notes." width="896">
    </picture>
  </a>
  <br>
  <sub>9&nbsp;s · Synthetic speech and a simulated text field · <a href="docs/images/saygoose/SayGoose-README-en.png">Still&nbsp;image</a></sub>
</p>

<a id="start"></a>

## Your first dictation

1. **Install SayGoose.** Choose **Fast** for a slower PC (Tiny, about 283 MB to download) or **High accuracy** for fewer errors (Turbo, about 1.83 GB).
2. **Check your microphone.** Click **Try dictating**, say a few words, then close the practice window.
3. **Open Notepad.** Hold <kbd>Ctrl</kbd> + <kbd>Win</kbd>, say “Let’s meet at ten” and release. Review the text before sending. SayGoose never presses Enter for you.

[Offline dictation on a CPU — model choice and a Notepad test](https://saygoose.com/guides/offline-dictation/)

<a id="verify"></a>

<details>
<summary>Verify the installer with SHA-256</summary>

The installer has no publisher signature. Windows may show a SmartScreen warning. [SHA256SUMS.txt](https://github.com/corpsense/saygoose/releases/download/v3.0.5/SHA256SUMS.txt)

Open PowerShell in your download folder and run

```powershell
Get-FileHash .\SayGooseSetup.exe -Algorithm SHA256
```

The expected SHA-256 digest for version 3.0.5 is

```text
F0B5004EFF047634557B9FAC7D1C7096548BE4D0F419883B13DF4D501AEE9D0F
```

If the digest differs, do not run the file. Download a fresh copy from this repository.

</details>

<details>
<summary>Setup, languages and audio</summary>

If dictation is slow on your CPU, try **Fast**. If there is no sound, select your microphone in **Settings → Audio** and run the test.

Setup downloads one model and components from Python.org, PyPI and Hugging Face. CUDA speeds up recognition on compatible NVIDIA graphics cards and adds about 1.2 GB. Leave it off if unsure. Both modes work offline on your CPU after setup.

To switch the interface to Russian, choose **Русский** in Setup or go to **Settings → General → Interface language** and save. To lock dictation to English, choose **Settings → Dictation → Spoken language → English**.

</details>

<details>
<summary>Practice dictation with synthetic speech · 9 s</summary>

[![Practice dictation with synthetic speech](docs/media/SayGoose.gif)](docs/media/SayGoose.mp4)

[MP4](docs/media/SayGoose.mp4)

</details>

<a id="keys"></a>

## Shortcuts

| Action | Default shortcut |
| :--- | :--- |
| Hold to dictate | Hold <kbd>Ctrl</kbd> + <kbd>Win</kbd> |
| Hands-free | Tap <kbd>Ctrl</kbd> + <kbd>Win</kbd> twice, then once to stop |
| Start or stop | <kbd>F9</kbd> |
| Cancel | <kbd>Esc</kbd> |
| Paste again | <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> |

Choose a text field before releasing the keys. If you see a prompt, click the field within 30 seconds. Press <kbd>Esc</kbd> to cancel. The prompt requires a cancel shortcut and is unavailable in Incognito.

<details>
<summary>What if my text doesn't appear?</summary>

Check **History** and make sure the selected field is editable. SayGoose restricts pasting into password fields and unsupported controls. If the click prompt is visible, click in the intended field. Once the prompt disappears, you can repeat the last dictation with <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd>.

</details>

<details>
<summary>Dictate into a terminal</summary>

In **Windows Terminal** or the **classic Windows console**, focus the input pane before you stop recording. SayGoose types a single line without pressing Enter or changing the clipboard. Review the text before running a command.

Line breaks, tabs and control characters become spaces in the terminal. History keeps the original formatting. Avoid dictating secrets. Terminal password prompts can look like normal input to Windows.

</details>

<a id="privacy"></a>

## Privacy

**Local only** is on by default. SayGoose keeps text history for 30 days and leaves audio storage off. You can change both in **Settings → Privacy**. Models and user data are stored on this PC.

Cloud transcription and editing are optional. If you enable cloud processing and supply your own OpenAI API key, SayGoose sends the relevant audio or text to OpenAI. Windows Credential Manager stores your key.

[Where text and audio are stored and how to test Incognito](https://saygoose.com/guides/privacy/)

<a id="models"></a>

## Settings and more models

<details>
<summary>Choose a model</summary>

- **Whisper Tiny** — Faster but less accurate when mixing languages (Fast · 78 MB)
- **Whisper Small** — Dictation across languages (Optional · 486 MB)
- **GigaAM v4** — Russian dictation on CPU (Optional download)
- **Whisper Turbo** — Multilingual dictation (High accuracy · default · 1.62 GB)
- **Whisper Large v3** — For more powerful hardware (Optional · 3.09 GB)

Go to **Settings → Dictation**, choose a local model and click **Download**. Each model works offline once downloaded. To accelerate Whisper on a compatible NVIDIA GPU, select CUDA during setup. This adds about 1.2 GB to the download.

</details>

<details>
<summary>Dictate in English and Russian</summary>

Whisper keeps each phrase in the language you speak. In **Settings → Dictation**, select **Auto · no translation** and leave **Detect language after pauses** on. When switching languages in a single recording, pause for just over a second between phrases. A switch in the middle of a sentence can be harder to detect.

Upgrading from 2.0.1 or earlier changes the old Russian speech setting to Auto once. If you prefer to lock the language, choose English or Russian again and save.

<details>
<summary>Show Whisper settings</summary>

![Whisper automatic language detection](docs/images/transcription-en.png)

</details>

</details>

<details>
<summary>Make SayGoose your own</summary>

| [General settings](docs/images/general-en.png) | [Keyboard shortcuts](docs/images/keys-en.png) |
| :---: | :---: |
| <img src="docs/images/general-en.png" alt="Start at sign-in, tray behavior, language and theme"> | <img src="docs/images/keys-en.png" alt="Custom shortcut controls"> |

- **Shortcuts.** Click a shortcut field, press the keys you want, release them and save.
- In **Settings → Text → First letter of dictation**, choose **A · Uppercase** (default) or **a · Lowercase**. Use lowercase to continue a sentence.
- **Audio.** By default, SayGoose lowers background audio by 50% while recording and restores the volume when you stop.
- **Dictionary and snippets.** Add names and terms you use often. Assign a short spoken phrase to a longer reply.
- **Background operation.** Start SayGoose at sign-in and keep it in the tray. Choose the energy-saving mode to reduce idle resource use.
- **Appearance.** Choose [light](docs/images/light-en.png), [dark](docs/images/dark-en.png) or the system theme.

</details>

<a id="migration"></a>

## Updates

**New in 3.0.5**<br>
Fixed missed clicks when a browser editor takes a moment to gain focus. SayGoose checks the destination again before inserting text. [Release notes](https://github.com/corpsense/saygoose/releases/tag/v3.0.5).

If the update check fails, quit SayGoose from the tray and run the installer above over your current version. Select your existing model and leave **Apply this mode to my existing dictation settings** off.

<details>
<summary>Automatic updates</summary>

**Using 2.0.3 or earlier?** Quit the app from the tray, then install 3.0.5 once to enable automatic updates.

Starting with 2.0.4, installed copies check GitHub at startup and once a day. SayGoose verifies a signed file list and downloads only changed application files in the background. Update checks send no recordings, transcripts or dictionary entries. Local dictation works offline.

When SayGoose says an update is ready, choose **Quit** from the tray menu. Closing the window may leave SayGoose running. The next launch uses the new version and keeps your settings, history, dictionary and models.

Under **Settings → Updates**, turn off **Install on quit** for notifications only. Turn off **Check automatically** to disable background checks. **Check now** is available any time.

<details>
<summary>Show update settings</summary>

![SayGoose update preferences](docs/images/update-en.png)

</details>

</details>

<details>
<summary>New in 3.0.0</summary>

- Your shortcuts, dictionary, models and history stay in place.
- The goose moves its beak with your voice. In **Settings → Widget**, turn off the motion or hide the goose.

![SayGoose · Widget](docs/images/widget-en.png)

</details>

## Resources

[saygoose.com](https://saygoose.com/) · [Compare tools](docs/choose.md) · [Benchmarks](docs/performance.md) · [Feedback or bug report](https://github.com/corpsense/saygoose/issues/new/choose)

[Build from source](docs/BUILD.md) · [Third-party components](docs/COMPONENTS.md) · [MIT](LICENSE) · [Earlier releases](https://github.com/corpsense/saygoose/releases)

[Press kit](docs/press/README.md) · [SayGoose-press.zip](https://github.com/corpsense/saygoose/releases/download/v3.0.5/SayGoose-press.zip)
