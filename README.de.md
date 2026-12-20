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

> **Flow heißt jetzt SayGoose.** [Flow → SayGoose](#migration)

<a href="https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe"><img width="218" src="docs/images/saygoose/download.png" alt="SayGoose 3.0.0 für Windows"></a>

[SayGoose 3.0.0 · Windows 10 / 11 x64 · 2.10 MiB](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · <code>saygoose.com</code> · [MIT](LICENSE)

<p align="center">
  <a href="#start">Erste Schritte</a> &nbsp; · &nbsp;
  <a href="#keys">Tastenkürzel</a> &nbsp; · &nbsp;
  <a href="#models">Modelle</a> &nbsp; · &nbsp;
  <a href="#privacy">Datenschutz</a> &nbsp; · &nbsp;
  <a href="docs/BUILD.de.md">Aus dem Quellcode bauen</a>
</p>

[![Übungsdiktat mit synthetischer Stimme und lokaler Erkennung.](docs/media/SayGoose.gif)](docs/media/SayGoose.mp4)

Übungsdiktat mit synthetischer Stimme und lokaler Erkennung. [MP4 · 9 s](docs/media/SayGoose.mp4)

[Programme vergleichen](docs/choose.de.md) · [Leistungsmessungen](docs/performance.de.md) · [Pressemappe](docs/press/README.de.md) · [Feedback oder Fehler melden](https://github.com/corpsense/whisper_local/issues/new/choose)

<a id="migration"></a>

## Flow heißt jetzt SayGoose.

Öffne in Flow 2.10.0 **Settings → Updates → Check now**. Einstellungen, Verlauf, Tastenkürzel, Wörterbuch, Textbausteine und Modelle bleiben erhalten. Für einen neuen Windows-Eintrag beende Flow im Infobereich und installiere SayGoose darüber. Wähle dein vorhandenes Modell und lass die Option zum Überschreiben des Modus deaktiviert.

Beide Dateinamen enthalten dasselbe Installationsprogramm ohne Authenticode-Signatur. Die App prüft weiterhin die Signatur des Update-Manifests.

[SayGooseSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · [FlowSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/FlowSetup.exe) · [SHA256SUMS.txt](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SHA256SUMS.txt) · [SayGoose-press.zip](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGoose-press.zip)

<a id="start"></a>

## Dein erstes Diktat

![Setup · Windows](docs/images/saygoose/setup.png)

1. [Lade SayGooseSetup.exe herunter](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe). Lass **High accuracy** mit Whisper Turbo (ca. 1,83 GB) ausgewählt oder wähle für einen langsameren PC **Fast** mit Tiny (ca. 283 MB). Klicke auf **Install**.
2. Klicke auf **Open SayGoose** und dann auf **Try dictating**. Jetzt kannst du offline diktieren. SayGoose erkennt die gesprochene Sprache automatisch.
3. Öffne den Windows-Editor, halte <kbd>Ctrl</kbd> + <kbd>Win</kbd> gedrückt, sag einen Satz und lass die Tasten los. SayGoose fügt den Text ein. Du kannst ihn vor dem Senden prüfen.

Das Installationsprogramm lädt ein Modell und Komponenten von Python.org, PyPI und Hugging Face herunter. CUDA beschleunigt die Erkennung auf kompatiblen NVIDIA-Grafikkarten und benötigt zusätzlich ca. 1,5 GB. Lass CUDA im Zweifel aus. Beide Modi funktionieren danach offline auf der CPU.

Die Oberfläche ist auf Englisch und Russisch verfügbar. Wähle **Русский** bei der Installation oder unter **Settings → General → Interface language** und speichere die Änderung. Für Diktate ausschließlich auf Englisch wähle **Settings → Dictation → Spoken language → English**.

<details>
<summary>Installationsdatei mit SHA-256 prüfen</summary>

Die Installationsdatei ist nicht digital signiert. Öffne PowerShell im Downloadordner und führe diesen Befehl aus.

```powershell
Get-FileHash .\SayGooseSetup.exe -Algorithm SHA256
```

Erwarteter SHA-256-Wert für Version 3.0.0

```text
C9679E3352D73F79941A0F9DE5EFD7171DA92EB8291B43607D67226163157D4F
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

## Neu in 3.0.0

- Flow heißt jetzt SayGoose. Einstellungen und Modelle bleiben erhalten.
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

**Nutzt du 2.0.3 oder älter?** Beende Flow über den Infobereich und [installiere einmal 3.0.0](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe), um automatische Updates zu aktivieren.

Ab 2.0.4 sucht die installierte App beim Start und täglich auf GitHub nach Updates. SayGoose prüft eine signierte Dateiliste und lädt nur geänderte Programmdateien im Hintergrund. Dabei werden keine Aufnahmen, Transkripte oder Wörterbucheinträge gesendet. Lokale Diktate funktionieren offline.

Ist das Update bereit, wähle **Quit** im Infobereich. Beim Schließen des Fensters kann SayGoose weiterlaufen. Beim nächsten Start nutzt die neue Version deine Einstellungen, den Verlauf, das Wörterbuch und die Modelle.

Deaktiviere unter **Settings → Updates** die Option **Install on quit**, wenn du nur Hinweise möchtest. **Check automatically** steuert die Hintergrundprüfungen. **Check now** ist jederzeit verfügbar.

<details>
<summary>Update-Einstellungen anzeigen</summary>

![Update-Optionen von SayGoose](docs/images/update-en.png)

</details>

<a id="privacy"></a>

## Datenschutz und lokale Speicherung

**Local only** ist voreingestellt. SayGoose speichert den Textverlauf 30 Tage lang und speichert standardmäßig kein Audio. Beides lässt sich unter **Settings → Privacy** ändern. Modelle und Nutzerdaten liegen in `%LOCALAPPDATA%\FlowVoice`.

Transkription und Bearbeitung in der Cloud sind optional. Aktivierst du sie mit deinem eigenen OpenAI-API-Schlüssel, sendet SayGoose die jeweiligen Audiodaten oder Texte an OpenAI. Die Windows-Anmeldeinformationsverwaltung speichert den Schlüssel.

<details>
<summary>Was tun, wenn der Text fehlt?</summary>

Prüfe **History** und ob das Feld bearbeitbar ist. SayGoose schränkt das Einfügen in Passwortfelder und nicht unterstützte Elemente ein. Solange der Hinweis sichtbar ist, klicke ins gewünschte Feld. Danach kannst du das letzte Diktat mit <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> erneut einfügen.

</details>

---

[Für Windows herunterladen](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · [Aus dem Quellcode bauen](docs/BUILD.de.md) · [Drittanbieterkomponenten](docs/COMPONENTS.de.md) · [Fehler melden](https://github.com/corpsense/whisper_local/issues) · [English](README.md)

<details>
<summary>Frühere Flow-Versionen</summary>

## Neu in 2.10.0

- Die überarbeiteten Einstellungen bieten direkten Zugriff auf Tastenkürzel, Mikrofon und Diktiersprache. Teste das Mikrofon direkt neben der Geräteauswahl.
- Kurze Beschreibungen erleichtern die Modellwahl. Hardware und Speicher findest du unter **Dictation → Advanced**.
- Prüfe Größe und Position des Aufnahme-Widgets vor dem Speichern. Mit ↑ und ↓ wechselst du den Bereich, mit Tab gelangst du zu den Feldern und mit Ctrl+S speicherst du.
- Modell, Tastenkürzel, Wörterbuch und Verlauf bleiben erhalten. Kein erneuter Modelldownload nötig.

## Neu in 2.9.1

- Ctrl + Alt und alle anderen Paare aus Ctrl, Alt, Shift und Win lassen sich jetzt ohne dritte Taste zuweisen.
- Halte das Tastenpaar zum Diktieren gedrückt oder tippe es zweimal für die freihändige Aufnahme an. Drücke es erneut zum Beenden. Verwende für Ctrl + Alt die linke Alt-Taste, um Konflikte mit AltGr zu vermeiden.

## Neu in 2.9.0

- Bei der Neuinstallation ist **High accuracy** mit Whisper Turbo für mehrsprachige Diktate voreingestellt. Es wird nur ein Modell geladen. Für langsamere PCs gibt es **Fast** mit Tiny.
- Ohne CUDA läuft Turbo auch dann auf der CPU, wenn Small oder Tiny installiert ist. Die Erkennung kann einige Sekunden dauern. NVIDIA-Beschleunigung ist optional.
- Updates behalten deine Modellwahl bei und laden keine Modelle herunter. Für den Wechsel von Small öffne **Settings → Dictation → Speech model → Whisper Turbo**, klicke bei Bedarf auf **Download** (ca. 1,62 GB), dann auf **Save**.

## Neu in 2.8.1

- Die Transkriptionseinstellungen zeigen dasselbe Modell wie die Startseite. Wenn ohne CUDA automatisch Small oder Tiny läuft, nennt ein Hinweis das gespeicherte Modell.
- Andere Änderungen erhalten deine Modellwahl. Um das aktuelle Modell auch mit CUDA zu nutzen, wähle es in der Liste aus und klicke auf **Save**.
- Das zusätzliche Modusfeld entfällt. Installationsoptionen und automatische Spracherkennung bleiben gleich.

## Neu in 2.8.0

- Diese Version nutzt standardmäßig Mixed languages mit Whisper Small. Fast setzt auf Whisper Tiny für langsamere PCs. Beide erkennen die Sprache ohne Übersetzung.
- Das Setup erklärt Downloadgröße und Nutzen der NVIDIA-Beschleunigung. CUDA ist zunächst aus.
- Updates behalten Einstellungen und laden keine Modelle. Zum Wechsel wähle **Settings → Dictation → Speech model → Whisper Small**, bei Bedarf **Download** (486 MB), dann **Save**.
- Ohne CUDA bevorzugt Auto bei Turbo- und Large-v3-Profilen ein installiertes Small vor Tiny. Die manuelle CPU-Wahl bleibt gültig.
- Flow wartet auch nach langer Transkription auf das Loslassen der Tasten.

## Neu in 2.7.1

- Flow prüft vor der NVIDIA-Beschleunigung die CUDA-Bibliotheken. CPU-Installationen überspringen den GPU-Test auch auf NVIDIA-PCs.
- Ohne CUDA nutzt Auto bei alten Turbo- oder Large-v3-Profilen ein installiertes Tiny, auch bei gespeicherter CUDA-Wahl. Die Modellwahl bleibt erhalten.
- Mit **Settings → Dictation → Advanced → Hardware → CPU** läuft das gewählte Modell unabhängig von der Geschwindigkeit auf der CPU. Keine zusätzlichen Downloads nötig.

## Neu in 2.7.0

- Setup und neue Profile starten auf Englisch. Russisch lässt sich im Setup oder später in den Einstellungen wählen.
- Nach der Installation (ca. 283 MB) ist Whisper Tiny für englische Offline-Diktate bereit. Für Russisch gibt es GigaAM separat.
- Updates behalten Sprache und Modelle. Nach GigaAM wähle für Englisch **Settings → Dictation → Whisper Tiny**, lade das Modell herunter und speichere die Auswahl.

## Neu in 2.6.1

- Der Webinstaller unterstützt `FlowSetup.exe --silent`. Beende Flow vorher über den Infobereich. Die CPU-Version wird für das aktuelle Konto installiert, ohne Flow zu starten.
- Windows zeigt Version und Herausgeber. Bei älteren Installationen genügt es, das neue Setup einmal auszuführen.
- Neue Messwerte zur Erkennung, Pressematerial und Feedbackformulare sind verfügbar.

## Neu in 2.6.0

- Unter **Settings → Shortcuts** sind einzelne Tasten und Kombinationen möglich, auch Buchstaben, Zahlen, Leerzeichen, Pfeile, Funktionstasten und Modifikatoren. Windows reserviert manche Tasten. Globale Kürzel können Eingaben in anderen Apps blockieren.
- Klicke neben einer Aktion auf **×** und speichere. Alle vier Kürzel lassen sich löschen. Ohne Cancel funktioniert Esc weder beim Aufnehmen noch beim Warten auf das Einfügen.
- Halte Ctrl, Shift, Alt oder Win allein etwa 160 ms gedrückt, um zu diktieren. Andere Aktionen starten beim Loslassen. Halten und doppeltes Drücken von Ctrl + Win funktionieren weiterhin.

## Neu in 2.5.0

- Installierte Versionen zeigen über Incognito eine Updatekarte. **Update now** prüft die Dateien, installiert das Update und startet Flow neu. Schließen blendet die Karte bis zum nächsten Start aus. Die Installation beim Beenden folgt deinen Einstellungen.
- Flow kennzeichnet Ctrl + Win als Kürzel, damit sich das Startmenü beim Loslassen seltener öffnet. Beide Win-Tasten funktionieren. Die Windows-Einstellungen zur Barrierefreiheit bleiben unverändert.

## Neu in 2.4.0

- Fehlt beim Stoppen ein aktives Feld, kannst du während der Erkennung eines anklicken. Scheitert das Einfügen, wartet Flow bis zu 30 Sekunden auf einen Klick in ein bearbeitbares Feld. Ein Fensterwechsel allein genügt nicht.
- Einfügen, Esc oder ein neues Diktat beenden das Warten. Der Verlauf folgt deinen Einstellungen. Inkognito und Übungen stellen keinen Text zurück. Drücke vor vertraulichen Eingaben im Terminal Esc, da Windows Passwortabfragen übersehen kann.
- Bei vorübergehenden Fehlern der Windows-Barrierefreiheit versucht es Flow erneut und wartet bis zu drei Sekunden auf die Tastenfreigabe.

## Neu in 2.3.7

- Der Tastaturfokus folgt der gewählten Einstellungsseite. Tab verlässt mehrzeilige Felder. Windows-Hilfstechnologien erkennen Mikrofonpegel, API-Schlüsselfeld und Editoren.
- Flow gibt geschlossene Dialoge für Verlauf, Wörterbuch, Textbausteine und App-Profile frei. Ein zweiter Start zeigt den Hinweis im Infobereich in deiner Sprache.

## Neu in 2.3.6

Neuinstallationen lassen ungenutzte Qt-Entwicklertools und Qt-Quick-Komponenten aus. Im Test unter Windows x64 belegte die Basis ohne Modelle **452 MB vor dem ersten Start**. Das Setup lädt dieselben geprüften Pakete. Updates behalten Bibliotheken und Modelle bei.

## Neu in 2.3.5

Flow wiederholt eine unterbrochene Updateanfrage einmal. Liefert GitHub eine ältere Datei, fordert Flow sie mit dem erwarteten SHA-256-Wert aus dem signierten Manifest erneut an. Schlägt die Prüfung wieder fehl, bleibt die aktuelle Version aktiv.

## Neu in 2.3.4

- Nach dem erneuten Anschließen des Mikrofons wähle **Settings → Audio → Refresh devices**. Die Auswahl bleibt bei vorübergehender Trennung erhalten. Beim Verlassen von Audio endet der Test.
- Beim Wechsel in den Energiesparmodus bricht Flow das Diktat ab. Starte danach per Tastenkürzel ein neues.
- Solange Flow läuft, versucht es bis zu 15 Sekunden, die Lautstärke eines getrennten Ausgangs wiederherzustellen. Manuelle Änderungen haben Vorrang.

## Neu in 2.3.3

- Beim PC-Wechsel bleibt die Aussprachepriorität im Wörterbuch erhalten. Scheitert der Export, bleibt die vorherige JSON-Datei intakt.
- Bearbeiten überschreibt keine anderen Einträge oder Textbausteine mehr unbemerkt. Beim Import kannst du das Zusammenführen bestätigen.
- App-Ersetzungen akzeptieren Namen wie `Code.exe`. Ein abschließendes Komma aktiviert bei deaktiviertem App-Kontext keine Regel mehr.

## Neu in 2.3.2

- Flow beobachtet nach der Aufnahme das gewählte Feld. Ein Feldwechsel im selben Fenster verhindert das Einfügen, selbst wenn du zurückkehrst.
- Vor dem Wiederherstellen prüft Flow die Zwischenablage auf neuere Inhalte. Bei Bildern oder Dateilisten erhalten mehrzeilige Windows-Edit-Felder mit vertikalem Bildlauf Text direkt. Bei anderen nicht unterstützten Feldern kann das Einfügen ausfallen.
- Lokale Formatierung schützt Wörterbuchschreibweisen, Links, E-Mail-Adressen und Inlinecode. In russischen Verneinungen wie „В пятницу нет в наличии бумаги“ bleibt der Tag erhalten.

## Neu in 2.3.1

Lange Links und App-Namen passen in Verlauf, Wörterbuch und Textbausteine. Schmale Fenster kürzen die Linkmitte nur in der Anzeige. Aus dem Verlauf kopierst du den ganzen Text.

Speichern und Löschen des optionalen OpenAI-API-Schlüssels in der Windows-Anmeldeinformationsverwaltung wurden korrigiert. Lokale Diktate brauchen keinen Schlüssel.

## Neu in 2.3

**Deinstallation unter Windows.** Beende Flow über den Infobereich, öffne Einstellungen → Apps, suche Flow und wähle Deinstallieren. Einstellungen, Verlauf, Wörterbuch, OpenAI-Schlüssel und Modelle bleiben standardmäßig erhalten. Um sie mitzulöschen, setze das Häkchen und bestätige erneut. Andere Dateien und Sicherungsordner früherer Installationen bleiben auf dem PC.

Ab 2.3 legt das Setup den Windows-Deinstallationseintrag an. Nach einem internen Update einer älteren Installation führe das neue Setup einmal aus.

## Neu in 2.2.1

- Flow schreibt in `contenteditable`-Bereiche in Chrome, wenn Windows die Bearbeitbarkeit bestätigt. Prüfungen auf Passwortfelder, Schreibschutz und Fokus bleiben aktiv.
- Unter **Settings → Updates** kannst du nach einem Update die vorige Version wiederherstellen, sofern Flow die alten Dateien auf der Festplatte prüfen kann. Bestätige und öffne Flow erneut. Einstellungen, Verlauf, Wörterbuch und Modelle bleiben erhalten. Die automatische Installation bleibt aus, bis du sie wieder aktivierst.

## Neu in 2.2

- **Settings → Dictation → Advanced → Check my PC** berücksichtigt Speicher, CUDA, Sprache und installierte Modelle ohne Downloads. Wähle Apply, prüfe die Einstellungen und speichere sie. Nutze Whisper für Englisch.
- Aktiviere den App-Kontext unter Privacy und wähle Local rules unter **AI processing**. In **Application rules** wählst du einzeiligen Text, lässt den Schlusspunkt weg oder nutzt nur Wörterbuch und Textbausteine. Exakte Treffer behalten ihre Formatierung.
- Das Setup lädt unterbrochene Paketabschnitte im selben Durchlauf erneut und prüft SHA-256. Internet bleibt erforderlich.

## Neu in 2.1

- Übe kurze und freihändige Diktate in zwei Schritten. Die Einblendung zeigt dein tatsächliches Stoppkürzel.
- Filtere die Statistik auf der Startseite nach heute, 7 Tagen, 30 Tagen oder dem gesamten Verlauf.
- Aktiviere **Game mode** im Infobereich oder unter General. Die Anzeige läuft mit bis zu 15 Bildern pro Sekunde. Nach 30 Sekunden Inaktivität entlädt Flow das Modell auch bei Always ready. Das nächste Diktat kann länger dauern.
- **Incognito** in Seitenleiste oder Infobereich bleibt bis zum Ausschalten oder Beenden aktiv. Ein installiertes lokales Modell ist erforderlich. Cloud, Verlauf, Audiospeicherung und Wiederholung entfallen. Flow tippt eine Zeile direkt ohne Zwischenablage. **Ist beim Stoppen kein geeignetes Feld aktiv, lässt sich der Text nicht wiederherstellen.** Der frühere Verlauf bleibt verfügbar. Die Ziel-App kann Text speichern.

</details>
