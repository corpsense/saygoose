<p align="center">
  <a href="README.md" title="English"><img src="docs/images/language-en.svg" width="86" alt="English"></a>
  <a href="README.ru.md" title="Русский"><img src="docs/images/language-ru.svg" width="92" alt="Русский"></a>
  <a href="README.uk.md" title="Українська"><img src="docs/images/language-uk.svg" width="115" alt="Українська"></a>
  <a href="README.de.md" title="Deutsch"><img src="docs/images/language-de-active.svg" width="84" alt="Deutsch"></a>
  <a href="README.pt-BR.md" title="Português (Brasil)"><img src="docs/images/language-pt-BR.svg" width="140" alt="Português (Brasil)"></a>
  <a href="README.es.md" title="Español"><img src="docs/images/language-es.svg" width="84" alt="Español"></a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/saygoose/dark.png">
  <img src="docs/images/saygoose/light.png" width="100%" alt="SayGoose. Your voice, in writing.">
</picture>

# SayGoose

<h3 align="center">Kostenlose Open-Source-Diktiersoftware für Windows</h3>

<p align="center">
  Sprich los, wechsle das Fenster und lass die Tasten los.<br>SayGoose wandelt deine Sprache direkt auf dem PC in Text um und fügt den Text an der Cursorposition ein.
</p>

<a href="https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe"><img width="218" src="docs/images/saygoose/download.png" alt="SayGoose 3.0.1 für Windows"></a>

[SayGoose 3.0.1 · Windows 10 / 11 x64 · 2.10 MiB](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) · [saygoose.com](https://saygoose.com) · [MIT](LICENSE)

<p align="center">
  <a href="#migration">Aktualisieren</a> &nbsp; · &nbsp;
  <a href="#start">Erste Schritte</a> &nbsp; · &nbsp;
  <a href="#keys">Tastenkürzel</a> &nbsp; · &nbsp;
  <a href="#models">Modelle</a> &nbsp; · &nbsp;
  <a href="#privacy">Datenschutz</a> &nbsp; · &nbsp;
  <a href="docs/BUILD.de.md">Aus dem Quellcode bauen</a>
</p>

[![Übungsdiktat mit synthetischer Stimme und lokaler Erkennung.](docs/media/SayGoose.gif)](docs/media/SayGoose.mp4)

Übungsdiktat mit synthetischer Stimme und lokaler Erkennung. [MP4 · 9 s](docs/media/SayGoose.mp4)

[Programme vergleichen](docs/choose.de.md) · [Leistungsmessungen](docs/performance.de.md) · [Pressemappe](docs/press/README.de.md) · [Feedback oder Fehler melden](https://github.com/corpsense/saygoose/issues/new/choose)

<a id="migration"></a>

## Eine vorhandene Installation aktualisieren

Öffne in Version 2.10.0 **Settings → Updates → Check now**. Einstellungen, Verlauf, Tastenkürzel, Wörterbuch, Textbausteine und Modelle bleiben erhalten. Für einen neuen Windows-Eintrag beende die App im Infobereich und installiere SayGoose darüber. Wähle dein vorhandenes Modell und lass die Option zum Überschreiben des Modus deaktiviert.

Das Windows-Installationsprogramm hat keine Authenticode-Signatur. Die App prüft die Signatur des Update-Manifests.

[SayGooseSetup.exe](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) · [SHA256SUMS.txt](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SHA256SUMS.txt) · [SayGoose-press.zip](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGoose-press.zip)

<a id="start"></a>

## Dein erstes Diktat

![Setup · Windows](docs/images/saygoose/setup.png)

1. [Lade SayGooseSetup.exe herunter](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe). Lass **High accuracy** mit Whisper Turbo (ca. 1,83 GB) ausgewählt oder wähle für einen langsameren PC **Fast** mit Tiny (ca. 283 MB). Klicke auf **Install**.
2. Klicke auf **Open SayGoose** und dann auf **Try dictating**. Jetzt kannst du offline diktieren. SayGoose erkennt die gesprochene Sprache automatisch.
3. Öffne den Windows-Editor, halte <kbd>Ctrl</kbd> + <kbd>Win</kbd> gedrückt, sag einen Satz und lass die Tasten los. SayGoose fügt den Text ein. Du kannst ihn vor dem Senden prüfen.

Bei langsamer CPU-Erkennung hilft der Modus **Fast**. Falls kein Ton ankommt, wähle unter **Settings → Audio** dein Mikrofon aus und teste es.

Das Installationsprogramm lädt ein Modell und Komponenten von Python.org, PyPI und Hugging Face herunter. CUDA beschleunigt die Erkennung auf kompatiblen NVIDIA-Grafikkarten und benötigt zusätzlich ca. 1,5 GB. Lass CUDA im Zweifel aus. Beide Modi funktionieren danach offline auf der CPU.

Die Oberfläche ist auf Englisch und Russisch verfügbar. Wähle **Русский** bei der Installation oder unter **Settings → General → Interface language** und speichere die Änderung. Für Diktate ausschließlich auf Englisch wähle **Settings → Dictation → Spoken language → English**.

<details>
<summary>Installationsdatei mit SHA-256 prüfen</summary>

Die Installationsdatei ist nicht digital signiert. Öffne PowerShell im Downloadordner und führe diesen Befehl aus.

```powershell
Get-FileHash .\SayGooseSetup.exe -Algorithm SHA256
```

Erwarteter SHA-256-Wert für Version 3.0.1

```text
2F23AC628D1048B7AEAB0E10446A4A5106C19F95A8154692F2390B10F63AB897
```

Bei einer Abweichung darfst du die Datei nicht ausführen. Lade sie erneut aus diesem Repository herunter.

</details>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/dark-en.png">
  <img src="docs/images/light-en.png" alt="Startseite von SayGoose mit Whisper Turbo auf der CPU" width="100%">
</picture>

<a id="keys"></a>

## Tastenkürzel für kurze Antworten und längere Notizen

| Aktion | Standardbelegung |
| :--- | :--- |
| Kurze Phrase diktieren | <kbd>Ctrl</kbd> + <kbd>Win</kbd> gedrückt halten und am Ende loslassen |
| Freihändig diktieren | <kbd>Ctrl</kbd> + <kbd>Win</kbd> zweimal kurz hintereinander drücken, zum Beenden noch einmal |
| Aufnahme mit einer Taste starten oder stoppen | <kbd>F9</kbd> |
| Aufnahme abbrechen | <kbd>Esc</kbd> |
| Letztes Ergebnis erneut einfügen | <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> |

<p align="center">
  <img src="docs/images/hands-free.png" width="264" alt="Anzeige für freihändiges Diktieren mit Timer und Tastenkürzel">
</p>

**Wähle das Feld erst zum Schluss.** Diktiere beim Lesen einer E-Mail, wechsle in den Chat, klicke ins Nachrichtenfeld und beende die Aufnahme. Falls kein Feld aktiv ist, hast du nach dem Hinweis 30 Sekunden Zeit, eines anzuklicken. Mit <kbd>Esc</kbd> brichst du das Einfügen ab. Bei aktiviertem Verlauf bleibt der Text unter **History** verfügbar.

## Im Terminal diktieren

Aktiviere in **Windows Terminal** oder der **klassischen Windows-Konsole** vor dem Aufnahmeende den Eingabebereich. SayGoose tippt eine Zeile ein, ohne die Eingabetaste zu drücken oder die Zwischenablage zu ändern. Prüfe den Befehl vor dem Ausführen.

Im Terminal werden Zeilenumbrüche, Tabulatoren und Steuerzeichen zu Leerzeichen. Der Verlauf behält die ursprüngliche Formatierung. Diktiere keine vertraulichen Daten. Windows kann eine Passwortabfrage im Terminal für eine normale Eingabe halten.

## Neu in 3.0.1

Übungsphrasen landen weder im Verlauf noch in anderen Apps, auch wenn der Fokus per Tab auf eine Schaltfläche wechselt. Das Installationsprogramm prüft Dateien unter einem kürzeren temporären Pfad.

## Neu in 3.0.0

- Einstellungen und Modelle bleiben erhalten.
- Die Gans bewegt den Schnabel beim Sprechen. Du kannst die Animation oder die Gans ausblenden.

![SayGoose · Widget](docs/images/widget-en.png)

## SayGoose anpassen

| [Allgemeine Einstellungen](docs/images/general-en.png) | [Tastenkürzel](docs/images/keys-en.png) |
| :---: | :---: |
| <img src="docs/images/general-en.png" alt="Autostart, Infobereich, Sprache und Design"> | <img src="docs/images/keys-en.png" alt="Tastenkürzel anpassen"> |

- **Tastenkürzel.** Klicke ins Feld, drücke die gewünschten Tasten, lass sie los und speichere.
- **Audio.** SayGoose senkt die Hintergrundlautstärke während der Aufnahme standardmäßig um 50 % und stellt sie danach wieder her.
- **Wörterbuch und Textbausteine.** Ergänze häufige Namen und Begriffe. Hinterlege eine längere Antwort für eine kurze gesprochene Phrase.
- **Hintergrundbetrieb.** Starte SayGoose bei der Anmeldung und lass es im Infobereich laufen. Der Energiesparmodus reduziert den Ressourcenverbrauch im Leerlauf.
- **Darstellung.** Wähle das [helle](docs/images/light-en.png), [dunkle](docs/images/dark-en.png) oder das Systemdesign.

<a id="models"></a>

## Auf Englisch und Russisch diktieren

Whisper behält die Sprache jeder Phrase bei. Wähle unter **Settings → Dictation** die Option **Auto · no translation** und lass **Detect language after pauses** aktiviert. Pausiere beim Sprachwechsel in derselben Aufnahme etwas länger als eine Sekunde. Wechsel mitten im Satz sind schwerer zu erkennen.

Beim Update von 2.0.1 oder älter wechselt die frühere Einstellung für Russisch einmalig zu Auto. Für eine feste Sprache wähle erneut Englisch oder Russisch und speichere.

<details>
<summary>Whisper-Einstellungen anzeigen</summary>

![Automatische Spracherkennung mit Whisper](docs/images/transcription-en.png)

</details>

## Modell auswählen

| Modell | Einsatz | Verfügbarkeit |
| :--- | :--- | :--- |
| **Whisper Tiny** | Schneller, bei Sprachwechseln ungenauer | Fast · 78 MB |
| **Whisper Small** | Diktate in mehreren Sprachen | Optional · 486 MB |
| **GigaAM v4** | Russisch auf der CPU | Optionaler Download |
| **Whisper Turbo** | Mehrsprachige Diktate | High accuracy · Standard · 1,62 GB |
| **Whisper Large v3** | Für leistungsstärkere PCs | Optional · 3,09 GB |

Wähle unter **Settings → Dictation** ein lokales Modell und klicke auf **Download**. Danach funktioniert jedes Modell offline. Für Whisper-Beschleunigung auf einer kompatiblen NVIDIA-GPU wähle CUDA im Setup. Das sind ca. 1,5 GB zusätzlich.

## Automatische Updates

**Nutzt du 2.0.3 oder älter?** Beende die App über den Infobereich und [installiere einmal 3.0.1](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe), um automatische Updates zu aktivieren.

Ab 2.0.4 sucht die installierte App beim Start und täglich auf GitHub nach Updates. SayGoose prüft eine signierte Dateiliste und lädt nur geänderte Programmdateien im Hintergrund. Dabei werden keine Aufnahmen, Transkripte oder Wörterbucheinträge gesendet. Lokale Diktate funktionieren offline.

Ist das Update bereit, wähle **Quit** im Infobereich. Beim Schließen des Fensters kann SayGoose weiterlaufen. Beim nächsten Start nutzt die neue Version deine Einstellungen, den Verlauf, das Wörterbuch und die Modelle.

Deaktiviere unter **Settings → Updates** die Option **Install on quit**, wenn du nur Hinweise möchtest. **Check automatically** steuert die Hintergrundprüfungen. **Check now** ist jederzeit verfügbar.

<details>
<summary>Update-Einstellungen anzeigen</summary>

![Update-Optionen von SayGoose](docs/images/update-en.png)

</details>

<a id="privacy"></a>

## Datenschutz und lokale Speicherung

**Local only** ist voreingestellt. SayGoose speichert den Textverlauf 30 Tage lang und speichert standardmäßig kein Audio. Beides lässt sich unter **Settings → Privacy** ändern. Modelle und Nutzerdaten bleiben auf diesem PC.

Transkription und Bearbeitung in der Cloud sind optional. Aktivierst du sie mit deinem eigenen OpenAI-API-Schlüssel, sendet SayGoose die jeweiligen Audiodaten oder Texte an OpenAI. Die Windows-Anmeldeinformationsverwaltung speichert den Schlüssel.

<details>
<summary>Was tun, wenn der Text fehlt?</summary>

Prüfe **History** und ob das Feld bearbeitbar ist. SayGoose schränkt das Einfügen in Passwortfelder und nicht unterstützte Elemente ein. Solange der Hinweis sichtbar ist, klicke ins gewünschte Feld. Danach kannst du das letzte Diktat mit <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> erneut einfügen.

</details>

---

[Für Windows herunterladen](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) · [Aus dem Quellcode bauen](docs/BUILD.de.md) · [Drittanbieterkomponenten](docs/COMPONENTS.de.md) · [Fehler melden](https://github.com/corpsense/saygoose/issues) · [English](README.md)

[Frühere Versionen](https://github.com/corpsense/saygoose/releases)
