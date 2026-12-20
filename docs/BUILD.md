**English** · [Русский](BUILD.ru.md) · [Українська](BUILD.uk.md) · [Deutsch](BUILD.de.md) · [Português (Brasil)](BUILD.pt-BR.md) · [Español](BUILD.es.md)

# Build SayGoose for Windows x64

Use 64-bit Python 3.12 and the C# compiler from .NET Framework 4.x at `%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`. Run the following in PowerShell from the repository root.

The Windows installer has no Authenticode signature. The app verifies the signature on each update manifest.

[SayGooseSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · [SHA256SUMS.txt](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SHA256SUMS.txt) · [SayGoose-press.zip](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGoose-press.zip)

```powershell
py -3.12 installer\build.py
Get-FileHash download\SayGooseSetup.exe -Algorithm SHA256
```

The build creates a byte-identical copy under the old filename for compatibility tests. Only SayGooseSetup.exe is published.

The build overwrites `download\SayGooseSetup.exe`. Update the SHA-256 digest in all six language versions of the README when publishing a new version. Timestamps can differ across builds.

## How setup works

- [build.py](../installer/build.py) compiles the [launcher](../installer/Launcher.cs), collects the files listed explicitly under `app/` and embeds the archive in the [installer](../installer/Setup.cs).
- The installer verifies the SHA-256 digest of embedded Python. [bootstrap.py](../installer/bootstrap.py) downloads the packages listed in [wheels.json](../installer/wheels.json), verifies their SHA-256 digests and uses [runtime_layout.py](../installer/runtime_layout.py) to unpack Qt Widgets, SVG, translations and platform plugins from the pinned PySide6 wheel. Other libraries are installed offline from the downloaded wheels. The temporary pip directory is discarded. Review the wheel layout and test both recognition modes in the installer when updating PySide6.
- SayGoose checks all files of the selected model (five for Whisper Turbo, four for Tiny) against a pinned revision and SHA-256 digests. Setup defaults to English. Choosing Russian sets the interface for a new profile. Setup installs SayGoose in `%LOCALAPPDATA%\Programs\FlowVoice` and stores settings and models separately in `%LOCALAPPDATA%\FlowVoice`. Quit SayGoose from the tray before reinstalling. The previous application directory stays alongside the new one with a `-previous` suffix.

## Verification

Run the base installer in a temporary directory to test component downloads and model loading. Verification leaves shortcuts and startup settings unchanged. Exit code zero indicates success.

```powershell
$check = Start-Process -FilePath .\download\SayGooseSetup.exe -ArgumentList '--verify' -WindowStyle Hidden -Wait -PassThru
$check.ExitCode
```

As of 2.3 this command also checks uninstall while preserving temporary app data. For both removal paths compile `installer/Maintenance.cs` and `tests/RemovalProbe.cs` together with csc.exe and run the result. The test leaves the registry and credential store untouched.

Use `--verify` for High accuracy with Turbo on CPU and `--verify-fast` for Fast on CPU. Reinstalling applies the chosen preset to an existing profile only with explicit opt-in.

To check NVIDIA acceleration, pass `--verify-gpu` followed by the path to an existing Whisper Tiny model folder. This downloads CUDA libraries into the temporary installation and requires Tiny to start on CUDA. Run `tests/test_bootstrap.py` to check recovery after a local HTTP disconnect and rejection of an invalid checksum.

After installing SayGoose, use its bundled interpreter and dependencies to test the source code.

```powershell
$python = "$env:LOCALAPPDATA\Programs\FlowVoice\.tools\py\python.exe"
& $python -B -c "import sys,unittest; sys.path[:0]=['app','tests']; unittest.main(module=None,argv=['tests','test_flow','test_updates','test_bootstrap','test_goose'])"
```

For a manual check, open **Try dictating**. Test hold-to-talk, double-tap, cancellation and pasting into Notepad. Disconnect from the network and repeat with a downloaded local model.

## Update channel

Installed builds fetch a [signed file list](../app/release.json) from GitHub. The stable [bootstrap module](../app/channel.py) checks Ed25519 signatures and SHA-256 file hashes. Changes to the bootstrap, key, file set or dependencies require a new installer. When distributing a fork, set your own channel URL and public key. Keep private signing keys outside the repository.

[Back to SayGoose](../README.md)
