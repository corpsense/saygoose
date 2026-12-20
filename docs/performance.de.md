[English](performance.md) · [Русский](performance.ru.md) · [Українська](performance.uk.md) · **Deutsch** · [Português (Brasil)](performance.pt-BR.md) · [Español](performance.es.md)

# Flow 2.6.0 · Lokale Spracherkennung

18. Dezember 2026. Windows x64, Ryzen 7 7700, 16 logische Prozessoren. GigaAM v4 auf der CPU, Profil Balanced. Getestet wurden die zehn kürzesten von 92 lokalen FLEURS-ru_ru-Testaufnahmen. Jede lief in einem eigenen Prozess mit Aufwärmphase, erster Dekodierung und drei Wiederholungen derselben Aufnahme. Der Windows-Dateicache wurde nicht geleert.

| Messgröße | p50 | p95 |
|---|---:|---:|
| Aufnahmedauer | 6,48 s | 7,15 s |
| Start und Aufwärmphase | 1 117 ms | 1 243 ms |
| Erste Dekodierung | 142 ms | 154 ms |
| Nach Aufwärmen, 30 Messungen | 134 ms | 144 ms |
| Prozessspeicher nach Wiederholungen | 400 MiB | 402 MiB |
| CPU bei fortlaufender Dekodierung | 21,89% | 24,86% |

psutil erfasste den abschließenden Arbeitssatz und die mittlere CPU-Last über drei Wiederholungen, normiert auf 16 Threads. Spitzenlast, Leerlauf, Oberfläche, Mikrofonaufnahme und Einfügen sind ausgenommen.

Im ersten Durchlauf betrug die Wortfehlerrate 2,56 % und die Zeichenfehlerrate 0,52 %. Grundlage war die Levenshtein-Distanz nach Normalisierung der Groß- und Kleinschreibung, der Satzzeichen und des russischen „ё“. Die kleine Stichprobe kurzer Aufnahmen erlaubt keine Prognose für allgemeine Diktate.

[Rohdaten ohne Audio oder Transkripte](measurements.json)

[Zurück zu SayGoose](../README.de.md)
