[English](BUILD.md) · [Русский](BUILD.ru.md) · [Українська](BUILD.uk.md) · **Deutsch** · [Português (Brasil)](BUILD.pt-BR.md) · [Español](BUILD.es.md)

# SayGoose für Windows x64 bauen

Verwende Python 3.12 (64 Bit) und den C#-Compiler aus .NET Framework 4.x unter `%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`. Führe die folgenden Befehle in PowerShell im Stammverzeichnis des Repositorys aus.

Das Windows-Installationsprogramm hat keine Authenticode-Signatur. Die App prüft die Signatur des Update-Manifests.

[SayGooseSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · [SHA256SUMS.txt](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SHA256SUMS.txt) · [SayGoose-press.zip](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGoose-press.zip)

```powershell
py -3.12 installer\build.py
Get-FileHash download\SayGooseSetup.exe -Algorithm SHA256
```

Für Kompatibilitätstests entsteht eine identische Kopie unter dem alten Dateinamen. Veröffentlicht wird nur SayGooseSetup.exe.

Der Build überschreibt `download\SayGooseSetup.exe`. Aktualisiere vor einer Veröffentlichung den SHA-256-Wert in allen Sprachversionen der README. Zeitstempel können je nach Build abweichen.

## So funktioniert das Setup

- [build.py](../installer/build.py) kompiliert das [Startprogramm](../installer/Launcher.cs), sammelt die ausdrücklich aufgeführten Dateien aus `app/` und bettet das Archiv ins [Installationsprogramm](../installer/Setup.cs) ein.
- Das Setup prüft den SHA-256-Wert des eingebetteten Python. [bootstrap.py](../installer/bootstrap.py) lädt die Pakete aus [wheels.json](../installer/wheels.json), prüft SHA-256 und entpackt mit [runtime_layout.py](../installer/runtime_layout.py) Qt Widgets, SVG, Übersetzungen und Plattform-Plugins aus dem festgelegten PySide6-Wheel. Weitere Bibliotheken werden offline aus den geladenen Wheels installiert. Das temporäre pip-Verzeichnis wird entfernt. Prüfe bei PySide6-Updates die Wheel-Struktur und teste beide Erkennungsmodi im Installationsprogramm.
- SayGoose prüft alle Modelldateien (fünf für Whisper Turbo, vier für Tiny) anhand einer festen Revision und der SHA-256-Werte. Das Setup startet auf Englisch. Die Wahl von Russisch legt die Oberfläche für ein neues Profil fest. SayGoose liegt in `%LOCALAPPDATA%\Programs\FlowVoice`, Einstellungen und Modelle in `%LOCALAPPDATA%\FlowVoice`. Beende SayGoose vor einer Neuinstallation über den Infobereich. Der bisherige Programmordner bleibt daneben mit dem Zusatz `-previous` erhalten.

## Überprüfung

Starte das Basissetup in einem temporären Verzeichnis, um den Download der Komponenten und das Laden des Modells zu prüfen. Verknüpfungen und Autostart bleiben unverändert. Exitcode 0 bedeutet Erfolg.

```powershell
$check = Start-Process -FilePath .\download\SayGooseSetup.exe -ArgumentList '--verify' -WindowStyle Hidden -Wait -PassThru
$check.ExitCode
```

Ab 2.3 prüft der Befehl auch die Deinstallation mit Erhalt der temporären App-Daten. Für beide Varianten kompiliere `installer/Maintenance.cs` und `tests/RemovalProbe.cs` gemeinsam mit csc.exe und führe das Ergebnis aus. Registrierung und Anmeldedatenspeicher bleiben unverändert.

Auf der CPU prüft `--verify` High accuracy mit Turbo und `--verify-fast` den Modus Fast. Eine Neuinstallation übernimmt die Vorgabe nur nach ausdrücklicher Zustimmung in ein vorhandenes Profil.

Für NVIDIA übergib `--verify-gpu` und den Pfad zu einem vorhandenen Whisper-Tiny-Ordner. Der Test lädt CUDA-Bibliotheken in die temporäre Installation und verlangt einen erfolgreichen Start von Tiny mit CUDA. Mit `tests/test_bootstrap.py` prüfst du die Wiederaufnahme nach einem lokalen HTTP-Abbruch und die Ablehnung falscher Prüfsummen.

Teste den Quellcode nach der Installation mit dem Interpreter und den Abhängigkeiten von SayGoose.

```powershell
$python = "$env:LOCALAPPDATA\Programs\FlowVoice\.tools\py\python.exe"
& $python -B -c "import sys,unittest; sys.path[:0]=['app','tests']; unittest.main(module=None,argv=['tests','test_flow','test_updates','test_bootstrap','test_goose'])"
```

Öffne **Try dictating**. Teste Gedrückthalten, Doppeldruck, Abbrechen und Einfügen im Windows-Editor. Trenne die Netzwerkverbindung und wiederhole den Test mit einem heruntergeladenen lokalen Modell.

## Updatekanal

Installierte Versionen laden eine [signierte Dateiliste](../app/release.json) von GitHub. Das stabile [Startmodul](../app/channel.py) prüft Ed25519-Signaturen und SHA-256-Dateihashes. Änderungen an Modul, Schlüssel, Dateisatz oder Abhängigkeiten erfordern einen neuen Installer. Nutze für einen Fork eine eigene Kanal-URL und einen eigenen öffentlichen Schlüssel. Bewahre private Signaturschlüssel außerhalb des Repositorys auf.

[Zurück zu SayGoose](../README.de.md)
