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

> **Flow is now SayGoose.** [Flow → SayGoose](#migration)

<a href="https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe"><img width="218" src="docs/images/saygoose/download.png" alt="Download SayGoose 3.0.0 for Windows"></a>

[SayGoose 3.0.0 · Windows 10 / 11 x64 · 2.10 MiB](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · <code>saygoose.com</code> · [MIT](LICENSE)

<p align="center">
  <a href="#start">Get started</a> &nbsp; · &nbsp;
  <a href="#keys">Shortcuts</a> &nbsp; · &nbsp;
  <a href="#models">Models</a> &nbsp; · &nbsp;
  <a href="#privacy">Privacy</a> &nbsp; · &nbsp;
  <a href="docs/BUILD.md">Build from source</a>
</p>

[![Practice session with synthetic speech. SayGoose recognises the audio on this PC and inserts the result.](docs/media/SayGoose.gif)](docs/media/SayGoose.mp4)

Practice session with synthetic speech. SayGoose recognises the audio on this PC and inserts the result. [MP4 · 9 s](docs/media/SayGoose.mp4)

[Compare tools](docs/choose.md) · [Benchmarks](docs/performance.md) · [Press kit](docs/press/README.md) · [Feedback or bug report](https://github.com/corpsense/whisper_local/issues/new/choose)

<a id="migration"></a>

## Flow is now SayGoose.

Already using Flow 2.10.0? Go to **Settings → Updates → Check now**. Install the update, or quit from the tray when prompted. Your settings, history, shortcuts, dictionary, snippets and downloaded models stay in place. To refresh the Windows shortcut and app name, quit Flow and run the new installer over it. Choose the model you already have and leave **Apply this mode to my existing dictation settings** off.

Both installer names contain the same unsigned Windows executable. The in-app update channel still verifies signed manifests.

[SayGooseSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · [FlowSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/FlowSetup.exe) · [SHA256SUMS.txt](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SHA256SUMS.txt) · [SayGoose-press.zip](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGoose-press.zip)

<a id="start"></a>

## Your first dictation

![Setup · Windows](docs/images/saygoose/setup.png)

1. [Download SayGooseSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe). Keep **High accuracy** with Whisper Turbo (about 1.83 GB), or choose **Fast** with Tiny for a slower PC (about 283 MB). Click **Install**.
2. Click **Open SayGoose** and choose **Try dictating**. You can now dictate offline in English. SayGoose detects the spoken language automatically.
3. Open Notepad, hold <kbd>Ctrl</kbd> + <kbd>Win</kbd>, say a sentence and release the keys. SayGoose pastes the text and leaves it for you to review before sending.

Setup downloads one model and components from Python.org, PyPI and Hugging Face. CUDA speeds up recognition on compatible NVIDIA graphics cards and adds about 1.5 GB. Leave it off if unsure. Both modes work offline on your CPU after setup.

To switch the interface to Russian, choose **Русский** in Setup or go to **Settings → General → Interface language** and save. To lock dictation to English, choose **Settings → Dictation → Spoken language → English**.

<details>
<summary>Verify the installer with SHA-256</summary>

The installer is unsigned. Open PowerShell in your download folder and run

```powershell
Get-FileHash .\SayGooseSetup.exe -Algorithm SHA256
```

The expected SHA-256 digest for version 3.0.0 is

```text
C9679E3352D73F79941A0F9DE5EFD7171DA92EB8291B43607D67226163157D4F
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

## New in 3.0.0

- Flow is now SayGoose. Your shortcuts, dictionary, models and history stay in place.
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

**Using 2.0.3 or earlier?** Quit Flow from the tray, then [install 3.0.0](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) once to enable automatic updates.

Starting with 2.0.4, installed copies check GitHub at startup and once a day. SayGoose verifies a signed file list and downloads only changed application files in the background. Update checks send no recordings, transcripts or dictionary entries. Local dictation works offline.

When SayGoose says an update is ready, choose **Quit** from the tray menu. Closing the window may leave SayGoose running. The next launch uses the new version and keeps your settings, history, dictionary and models.

Under **Settings → Updates**, turn off **Install on quit** for notifications only. Turn off **Check automatically** to disable background checks. **Check now** is available any time.

<details>
<summary>Show update settings</summary>

![SayGoose update preferences](docs/images/update-en.png)

</details>

<a id="privacy"></a>

## Privacy and local storage

**Local only** is on by default. SayGoose keeps text history for 30 days and leaves audio storage off. You can change both in **Settings → Privacy**. Models and user data live in `%LOCALAPPDATA%\FlowVoice`.

Cloud transcription and editing are optional. If you enable cloud processing and supply your own OpenAI API key, SayGoose sends the relevant audio or text to OpenAI. Windows Credential Manager stores your key.

<details>
<summary>What if my text doesn't appear?</summary>

Check **History** and make sure the selected field is editable. SayGoose restricts pasting into password fields and unsupported controls. If the click prompt is visible, click in the intended field. Once the prompt disappears, you can repeat the last dictation with <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd>.

</details>

---

[Download for Windows](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · [Build from source](docs/BUILD.md) · [Third-party components](docs/COMPONENTS.md) · [Report an issue](https://github.com/corpsense/whisper_local/issues) · [Русский](README.ru.md)

<details>
<summary>Flow release history</summary>

## New in 2.10.0

- The new Settings layout puts shortcuts, microphone selection and dictation language within easy reach. Test your microphone right beside the device picker.
- Speech models have short descriptions. Hardware controls and memory options are under **Dictation → Advanced**.
- Preview the recording widget’s size and position before saving. Use ↑ and ↓ to change sections, Tab to enter one, and Ctrl+S to save.
- This update keeps your model, shortcuts, dictionary and history. No new model download is required.

## New in 2.9.1

- Record Ctrl + Alt or any pair of Ctrl, Alt, Shift and Win by releasing the keys. A third key is optional.
- With a pair assigned to Hold to talk, hold for a short phrase or double-tap for hands-free recording. Press the pair once more to finish. Use left Alt for Ctrl + Alt to avoid AltGr.

## New in 2.9.0

- New installations default to High accuracy with Whisper Turbo for multilingual dictation. Setup downloads only one model. Fast with Tiny remains available for less powerful PCs.
- Without CUDA, your installed Turbo model runs on the CPU even when Small or Tiny is also present. Recognition can take several seconds. NVIDIA acceleration remains optional.
- Updates keep your saved model and skip model downloads. To switch from Small, open **Settings → Dictation → Speech model → Whisper Turbo**, choose **Download** if needed (about 1.62 GB), then **Save**.

## New in 2.8.1

- Transcription settings open on the same local model shown on Home. When Flow automatically uses Small or Tiny without CUDA, a note explains which model you saved.
- Saving other settings keeps your original model preference. To keep using the current model even with CUDA, select it in the list and choose **Save**.
- Removed the extra mode panel from settings. Setup choices and automatic language detection are unchanged.

## New in 2.8.0

- New installations default to Mixed languages with Whisper Small. Fast uses Whisper Tiny for slower PCs. Both detect the spoken language automatically and transcribe without translation.
- Setup explains the download size and when NVIDIA acceleration helps. CUDA stays off by default.
- Updates keep your preferences and skip model downloads. To switch, open **Settings → Dictation → Speech model → Whisper Small**, click **Download** if needed (about 486 MB) and choose **Save**.
- Without CUDA, Auto prefers an installed Small over Tiny for saved Turbo and Large v3 profiles. Explicit CPU selections are respected.
- Flow now waits for held keys to be released even after a slow transcription.

## New in 2.7.1

- Flow checks for the installed CUDA libraries before trying NVIDIA acceleration. CPU-only setups skip the GPU probe, even on PCs with an NVIDIA card.
- Without CUDA, Auto uses an installed Whisper Tiny when an older profile selects Turbo or Large v3. This also covers a saved CUDA setting. Your model preference stays intact.
- To run the selected model on the CPU regardless of speed, choose **Settings → Dictation → Advanced → Hardware → CPU**. No additional downloads are required for this update.

## New in 2.7.0

- Setup and new profiles start in English. Select Russian in Setup or switch languages later in Settings.
- Whisper Tiny is ready for offline English dictation after setup. The base download is about 283 MB. GigaAM is available separately for Russian.
- Updates keep your interface language and installed models. If you previously used GigaAM, choose **Settings → Dictation → Whisper Tiny**, download it and save to dictate in English.

## New in 2.6.1

- The network installer supports `FlowSetup.exe --silent`. Quit Flow from the tray first. This installs the CPU build for the current user without opening Flow.
- Windows now displays the installed version and publisher. Existing users can run the new installer once to add these details.
- New recognition benchmarks, press resources and feedback forms are available.

## New in 2.6.0

- Choose a single key or a combination in **Settings → Shortcuts**. Letters, digits, Space, arrows, function keys and individual modifiers are supported. Windows may reserve some keys. A global shortcut can prevent typing that key in other apps.
- Click **×** beside any action and save to disable it. You can clear all four shortcuts. Clearing Cancel also disables Esc during recording and while waiting to paste.
- Hold a lone Ctrl, Shift, Alt or Win for about 160 ms without further input to dictate. Other actions fire on release. The original Ctrl + Win hold and double-tap gestures still work.

## New in 2.5.0

- Installed copies show a small update card above Incognito in the sidebar. Choose **Update now** to verify the files, install and restart Flow. Closing the card hides that version until the next launch. Automatic installation on quit follows your settings.
- Flow now marks Ctrl + Win as a shortcut to reduce accidental Start menu activation when you release Win. Both Windows keys are supported. Windows accessibility settings stay unchanged.

## New in 2.4.0

- If no field is selected when you stop, you can click a field during transcription. If insertion fails, Flow waits up to 30 seconds for a click in an editable field. Switching windows alone won’t insert text.
- A successful insertion, Esc or a new dictation ends the wait. History follows your settings. Incognito and practice sessions never queue text. Before entering secrets in a terminal, cancel the prompt with Esc. Terminals may not report password prompts to Windows.
- Flow retries temporary Windows accessibility failures and allows up to three seconds for shortcut keys to be released.

## New in 2.3.7

- Keyboard focus follows the selected Settings page. Tab now moves out of multiline fields. Windows accessibility tools can identify the microphone meter, API key field and editors.
- Flow releases closed history, dictionary, snippet and app profile dialogs. Opening Flow a second time shows the tray hint in your selected language.

## New in 2.3.6

Fresh installations skip unused Qt development tools and Qt Quick components. In our Windows x64 check, the base app took **452 MB before first launch**, excluding models. Setup still downloads the same verified packages. App updates leave your installed libraries and models in place.

## New in 2.3.5

Flow retries an interrupted update request once. If GitHub serves a file from an older release, Flow requests it again using the expected SHA-256 from the signed manifest. If verification still fails, your current version stays active.

## New in 2.3.4

- Reconnected a microphone? Go to **Settings → Audio → Refresh devices**. Flow keeps the selected input even when it’s temporarily unavailable. Leaving Audio stops the microphone test.
- When Windows signals sleep, Flow cancels the current dictation. Start a new one with your shortcut after waking up.
- If a disconnected audio output can’t restore its volume immediately, Flow retries for up to 15 seconds while running. Your manual volume changes take priority.

## New in 2.3.3

- Moving your dictionary to another PC keeps the same pronunciation priority. If an export fails, your previous JSON file stays intact.
- Editing an entry can no longer silently replace a different dictionary entry or snippet. You can still confirm a merge when importing.
- App-specific replacements accept names like `Code.exe`. A trailing comma no longer makes a rule apply when app context is off.

## New in 2.3.2

- Flow watches the selected field after recording stops. If it detects a change within the same window, it skips the paste even if you return to the original field.
- Clipboard restoration checks for a newer copy. Standard Windows multiline Edit controls with vertical scrolling can receive text directly when the clipboard contains an image or file list. Other unsupported targets may skip the paste.
- Local formatting now protects dictionary spellings, links, email addresses and inline code. A Russian negative statement like “В пятницу нет в наличии бумаги” keeps its date.

## New in 2.3.1

Long links and app names now fit in History, Dictionary and Snippets. In a narrow window, the middle of a long link is shortened on screen. Copy in History still gives you the full text.

Fixed saving and clearing an optional OpenAI API key in Windows Credential Manager. Local dictation works without a key.

## New in 2.3

**Uninstall from Windows.** Quit Flow from the tray, open Settings → Apps, find Flow and select Uninstall. By default, your settings, history, dictionary, OpenAI key and models stay on the PC. To delete them too, select the checkbox and confirm a second time. Other user files and backup folders from prior installations stay on disk.

Setup 2.3 or later registers the Windows uninstall entry. If you received the app update through the built-in channel from an older installation, run the new installer once to add that entry.

## New in 2.2.1

- Flow can type into Chrome `contenteditable` blocks when Windows confirms a writable text range. Password, read-only and focus checks stay in place.
- Open **Settings → Updates** to restore the previous version. The option appears after an update when an installed copy can verify its previous files on disk. Confirm, then reopen Flow. Your settings, history, dictionary and models stay in place. Automatic installation turns off until you enable it again.

## New in 2.2

- Open **Settings → Dictation → Advanced → Check my PC** for an estimate based on available memory, CUDA support, language and installed models. No downloads. Choose Apply, review the settings and save. Use Whisper for English.
- Enable app context in Privacy and choose Local rules under **AI processing**. In **Application rules**, select single-line text, skip the automatic final period or keep just your dictionary and snippets. Exact snippet matches retain their formatting.
- Setup retries interrupted package ranges within the current installation and checks SHA-256. Internet access is still required during setup.

## New in 2.1

- Practice short phrases and hands-free recording in two steps. The overlay shows the actual stop shortcut, including custom bindings.
- Filter Home statistics by today, 7 days, 30 days or all saved history.
- Turn on **Game mode** from the tray or General settings. The overlay updates at up to 15 fps. Flow unloads the model after 30 seconds idle, even in Always ready. The next dictation may take longer.
- Turn on **Incognito** in the sidebar or tray until you switch it off or quit. It requires an installed local model. Flow keeps these dictations out of cloud processing, history, audio storage and repeat. Text goes directly to the target in one line without using the clipboard. **If no eligible field is focused when you stop, the text cannot be recovered.** Previous history stays available. The destination app can still save text.

</details>
