<p align="center">
  <a href="README.md">English</a> &nbsp; <a href="README.ru.md">Русский</a> &nbsp; <a href="README.uk.md">Українська</a> &nbsp; <strong>Deutsch</strong> &nbsp; <a href="README.pt-BR.md">Português</a> &nbsp; <a href="README.es.md">Español</a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/press/saygoose-dark.svg">
    <img src="docs/press/saygoose-light.svg" width="290" alt="SayGoose">
  </picture>
</p>

<h1 align="center">Kostenlose Spracheingabe für Windows</h1>

<p align="center">
  Halte <kbd>Ctrl</kbd> + <kbd>Win</kbd> gedrückt, sprich und lass die Tasten los.<br>SayGoose erkennt Sprache auf deinem PC und funktioniert nach der Installation offline.
</p>

<p align="center">
  <a href="https://github.com/corpsense/saygoose/releases/download/v3.0.4/SayGooseSetup.exe"><img src="docs/images/download-de.svg" width="274" alt="Für Windows herunterladen"></a>
</p>

<p align="center">
  Windows 10/11 x64 · <a href="https://github.com/corpsense/saygoose/releases/tag/v3.0.4">v3.0.4</a> · 2.15&nbsp;MiB<br>
  Nicht signierter Installer · <a href="#verify">SHA-256</a>
</p>

<p align="center">
  <a href="#start">Schnellstart</a> &nbsp; <a href="#keys">Tastenkürzel</a> &nbsp; <a href="#privacy">Datenschutz</a> &nbsp; <a href="#migration">Updates</a>
</p>

<p align="center">
  <a href="https://saygoose.com/">
    <picture>
      <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/saygoose/SayGoose-README-en.png">
      <img src="docs/images/saygoose/SayGoose-README-en.gif" alt="Halte Strg + Win gedrückt und diktiere. Lasse die Tasten los, um den Satz in die Notizen einzufügen." width="896">
    </picture>
  </a>
  <br>
  <sub>9&nbsp;s · Synthetische Sprache und simuliertes Textfeld · <a href="docs/images/saygoose/SayGoose-README-en.png">Standbild</a></sub>
</p>

<a id="start"></a>

## Dein erstes Diktat

1. **Installiere SayGoose.** Wähle **Fast** (Tiny, ca. 283 MB) für langsamere PCs oder **High accuracy** (Turbo, ca. 1,83 GB) für höhere Genauigkeit.
2. **Prüfe das Mikrofon.** Öffne **Try dictating**, sprich ein paar Wörter und schließe das Übungsfenster.
3. **Öffne den Windows-Editor.** Halte <kbd>Ctrl</kbd> + <kbd>Win</kbd> gedrückt, sag „Wir treffen uns morgen um zehn“ und lass die Tasten los. SayGoose drückt die Eingabetaste nicht für dich.

<a id="verify"></a>

<details>
<summary>Installationsdatei mit SHA-256 prüfen</summary>

Das Installationsprogramm hat keine Herausgebersignatur. Windows kann eine SmartScreen-Warnung anzeigen. [SHA256SUMS.txt](https://github.com/corpsense/saygoose/releases/download/v3.0.4/SHA256SUMS.txt)

Öffne PowerShell im Downloadordner und führe diesen Befehl aus.

```powershell
Get-FileHash .\SayGooseSetup.exe -Algorithm SHA256
```

Erwarteter SHA-256-Wert für Version 3.0.4

```text
1DBAD80E1846862CB11D83D31FDBCF1527D9E4E23925EDC0E1D0BBC313487C9D
```

Bei einer Abweichung darfst du die Datei nicht ausführen. Lade sie erneut aus diesem Repository herunter.

</details>

<details>
<summary>Installation, Sprache und Ton</summary>

Bei langsamer CPU-Erkennung hilft der Modus **Fast**. Falls kein Ton ankommt, wähle unter **Settings → Audio** dein Mikrofon aus und teste es.

Das Installationsprogramm lädt ein Modell und Komponenten von Python.org, PyPI und Hugging Face herunter. CUDA beschleunigt die Erkennung auf kompatiblen NVIDIA-Grafikkarten und benötigt zusätzlich ca. 1,2 GB. Lass CUDA im Zweifel aus. Beide Modi funktionieren danach offline auf der CPU.

Die Oberfläche ist auf Englisch und Russisch verfügbar. Wähle **Русский** bei der Installation oder unter **Settings → General → Interface language** und speichere die Änderung. Für Diktate ausschließlich auf Englisch wähle **Settings → Dictation → Spoken language → English**.

</details>

<details>
<summary>Probediktat mit synthetischer Stimme · 9 s</summary>

[![Probediktat mit synthetischer Stimme](docs/media/SayGoose.gif)](docs/media/SayGoose.mp4)

[MP4](docs/media/SayGoose.mp4)

</details>

<a id="keys"></a>

## Tastenkürzel

| Aktion | Standardbelegung |
| :--- | :--- |
| Diktieren | <kbd>Ctrl</kbd> + <kbd>Win</kbd> halten |
| Freihändig | Zweimal <kbd>Ctrl</kbd> + <kbd>Win</kbd>, zum Beenden noch einmal |
| Start und Stopp | <kbd>F9</kbd> |
| Abbrechen | <kbd>Esc</kbd> |
| Erneut einfügen | <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> |

Wähle das Textfeld vor dem Loslassen der Tasten aus. Wenn ein Hinweis erscheint, klicke innerhalb von 30 Sekunden in das Feld. Mit <kbd>Esc</kbd> brichst du ab. Der Hinweis setzt eine Abbruchtaste voraus und ist im Inkognitomodus deaktiviert.

<details>
<summary>Was tun, wenn der Text fehlt?</summary>

Prüfe **History** und ob das Feld bearbeitbar ist. SayGoose schränkt das Einfügen in Passwortfelder und nicht unterstützte Elemente ein. Solange der Hinweis sichtbar ist, klicke ins gewünschte Feld. Danach kannst du das letzte Diktat mit <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> erneut einfügen.

</details>

<details>
<summary>Im Terminal diktieren</summary>

Aktiviere in **Windows Terminal** oder der **klassischen Windows-Konsole** vor dem Aufnahmeende den Eingabebereich. SayGoose tippt eine Zeile ein, ohne die Eingabetaste zu drücken oder die Zwischenablage zu ändern. Prüfe den Befehl vor dem Ausführen.

Im Terminal werden Zeilenumbrüche, Tabulatoren und Steuerzeichen zu Leerzeichen. Der Verlauf behält die ursprüngliche Formatierung. Diktiere keine vertraulichen Daten. Windows kann eine Passwortabfrage im Terminal für eine normale Eingabe halten.

</details>

<a id="privacy"></a>

## Datenschutz

**Local only** ist voreingestellt. SayGoose speichert den Textverlauf 30 Tage lang und speichert standardmäßig kein Audio. Beides lässt sich unter **Settings → Privacy** ändern. Modelle und Nutzerdaten bleiben auf diesem PC.

Transkription und Bearbeitung in der Cloud sind optional. Aktivierst du sie mit deinem eigenen OpenAI-API-Schlüssel, sendet SayGoose die jeweiligen Audiodaten oder Texte an OpenAI. Die Windows-Anmeldeinformationsverwaltung speichert den Schlüssel.

<a id="models"></a>

## Einstellungen und Modellwahl

<details>
<summary>Modell auswählen</summary>

- **Whisper Tiny** — Schneller, bei Sprachwechseln ungenauer (Fast · 78 MB)
- **Whisper Small** — Diktate in mehreren Sprachen (Optional · 486 MB)
- **GigaAM v4** — Russisch auf der CPU (Optionaler Download)
- **Whisper Turbo** — Mehrsprachige Diktate (High accuracy · Standard · 1,62 GB)
- **Whisper Large v3** — Für leistungsstärkere PCs (Optional · 3,09 GB)

Wähle unter **Settings → Dictation** ein lokales Modell und klicke auf **Download**. Danach funktioniert jedes Modell offline. Für Whisper-Beschleunigung auf einer kompatiblen NVIDIA-GPU wähle CUDA im Setup. Das sind ca. 1,2 GB zusätzlich.

</details>

<details>
<summary>Auf Englisch und Russisch diktieren</summary>

Whisper behält die Sprache jeder Phrase bei. Wähle unter **Settings → Dictation** die Option **Auto · no translation** und lass **Detect language after pauses** aktiviert. Pausiere beim Sprachwechsel in derselben Aufnahme etwas länger als eine Sekunde. Wechsel mitten im Satz sind schwerer zu erkennen.

Beim Update von 2.0.1 oder älter wechselt die frühere Einstellung für Russisch einmalig zu Auto. Für eine feste Sprache wähle erneut Englisch oder Russisch und speichere.

<details>
<summary>Whisper-Einstellungen anzeigen</summary>

![Automatische Spracherkennung mit Whisper](docs/images/transcription-en.png)

</details>

</details>

<details>
<summary>SayGoose anpassen</summary>

| [Allgemeine Einstellungen](docs/images/general-en.png) | [Tastenkürzel](docs/images/keys-en.png) |
| :---: | :---: |
| <img src="docs/images/general-en.png" alt="Autostart, Infobereich, Sprache und Design"> | <img src="docs/images/keys-en.png" alt="Tastenkürzel anpassen"> |

- **Tastenkürzel.** Klicke ins Feld, drücke die gewünschten Tasten, lass sie los und speichere.
- Unter **Settings → Text → First letter of dictation** kannst du mit einem Großbuchstaben (Standard) oder einem Kleinbuchstaben beginnen, um einen Satz fortzusetzen.
- **Audio.** SayGoose senkt die Hintergrundlautstärke während der Aufnahme standardmäßig um 50 % und stellt sie danach wieder her.
- **Wörterbuch und Textbausteine.** Ergänze häufige Namen und Begriffe. Hinterlege eine längere Antwort für eine kurze gesprochene Phrase.
- **Hintergrundbetrieb.** Starte SayGoose bei der Anmeldung und lass es im Infobereich laufen. Der Energiesparmodus reduziert den Ressourcenverbrauch im Leerlauf.
- **Darstellung.** Wähle das [helle](docs/images/light-en.png), [dunkle](docs/images/dark-en.png) oder das Systemdesign.

</details>

<a id="migration"></a>

## Updates

**Neu in 3.0.4**<br>
Das Einfügen in Browser-Chats und in die klassische Windows-Konsole funktioniert wieder. Wenn kein Eingabefeld erkannt wird, haben Sie 30 Sekunden Zeit, eines anzuklicken. [Alle Änderungen](https://github.com/corpsense/saygoose/releases/tag/v3.0.4).

Falls die Suche nach Updates fehlschlägt, beende SayGoose im Infobereich und installiere es über die vorhandene Version. Wähle das vorhandene Modell und lass die Option zum Überschreiben der Einstellungen deaktiviert.

<details>
<summary>Automatische Updates</summary>

**Nutzt du 2.0.3 oder älter?** Beende die App über den Infobereich und installiere einmal 3.0.4, um automatische Updates zu aktivieren.

Ab 2.0.4 sucht die installierte App beim Start und täglich auf GitHub nach Updates. SayGoose prüft eine signierte Dateiliste und lädt nur geänderte Programmdateien im Hintergrund. Dabei werden keine Aufnahmen, Transkripte oder Wörterbucheinträge gesendet. Lokale Diktate funktionieren offline.

Ist das Update bereit, wähle **Quit** im Infobereich. Beim Schließen des Fensters kann SayGoose weiterlaufen. Beim nächsten Start nutzt die neue Version deine Einstellungen, den Verlauf, das Wörterbuch und die Modelle.

Deaktiviere unter **Settings → Updates** die Option **Install on quit**, wenn du nur Hinweise möchtest. **Check automatically** steuert die Hintergrundprüfungen. **Check now** ist jederzeit verfügbar.

<details>
<summary>Update-Einstellungen anzeigen</summary>

![Update-Optionen von SayGoose](docs/images/update-en.png)

</details>

</details>

<details>
<summary>Neu in 3.0.0</summary>

- Einstellungen und Modelle bleiben erhalten.
- Die Gans bewegt den Schnabel beim Sprechen. Du kannst die Animation oder die Gans ausblenden.

![SayGoose · Widget](docs/images/widget-en.png)

</details>

## Weitere Informationen

[saygoose.com](https://saygoose.com/) · [Programme vergleichen](docs/choose.de.md) · [Leistungsmessungen](docs/performance.de.md) · [Feedback oder Fehler melden](https://github.com/corpsense/saygoose/issues/new/choose)

[Aus dem Quellcode bauen](docs/BUILD.de.md) · [Drittanbieterkomponenten](docs/COMPONENTS.de.md) · [MIT](LICENSE) · [Frühere Versionen](https://github.com/corpsense/saygoose/releases)

[Pressemappe](docs/press/README.de.md) · [SayGoose-press.zip](https://github.com/corpsense/saygoose/releases/download/v3.0.4/SayGoose-press.zip)
