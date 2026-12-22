[English](performance.md) · [Русский](performance.ru.md) · [Українська](performance.uk.md) · [Deutsch](performance.de.md) · [Português (Brasil)](performance.pt-BR.md) · **Español**

# 3.0.3 · Tiempo desde que se sueltan las teclas hasta la inserción

22 de diciembre de 2026. Mediana de tres pruebas por configuración con el modelo ya cargado en un PC con Windows (Ryzen 7 7700, RTX 3060). Se usaron reconocimiento local y dos campos de prueba. Se simularon el micrófono, el cambio de foco y las pulsaciones de teclas. Ambas versiones recibieron la misma grabación sintética para cada modelo. Los resultados dependen del equipo y de la voz.

| Modelo | 3.0.2 (ms) | 3.0.3 (ms) |
|---|---:|---:|
| Whisper Tiny · CPU | 514 | 403 |
| Whisper Small · CPU | 2646 | 1622 |
| Whisper Turbo · CPU | 9012 | 4595 |
| Whisper Turbo · CUDA | 1023 | 729 |
| GigaAM v4 · CPU | 218 | 233 |

## Prueba anterior · 2.6.0 · Reconocimiento de voz local

18 de diciembre de 2026. Windows x64, Ryzen 7 7700, 16 procesadores lógicos. GigaAM v4 en la CPU, perfil Balanced. Se usaron los diez clips más cortos de 92 muestras locales de prueba de FLEURS ru_ru. Cada clip se ejecutó en un proceso nuevo con calentamiento, una decodificación inicial y tres repeticiones del mismo audio. No se vació la caché de archivos de Windows.

| Métrica | p50 | p95 |
|---|---:|---:|
| Duración del clip | 6,48 s | 7,15 s |
| Inicio y calentamiento | 1 117 ms | 1 243 ms |
| Primera decodificación | 142 ms | 154 ms |
| Tras el calentamiento, 30 muestras | 134 ms | 144 ms |
| Memoria del proceso tras las repeticiones | 400 MiB | 402 MiB |
| CPU en decodificación continua | 21,89% | 24,86% |

psutil midió el conjunto de trabajo final y la carga media de CPU en tres repeticiones, normalizada a 16 hilos. Se excluyen picos, inactividad, interfaz, grabación de micrófono e inserción de texto.

Las primeras pasadas dieron un 2,56 % de error por palabra y un 0,52 % por carácter según la distancia de Levenshtein tras normalizar mayúsculas, puntuación y la letra rusa «ё». Esta pequeña muestra de clips breves no predice la precisión del dictado general.

[Mediciones originales sin audio ni transcripciones](measurements.json)

[Volver a SayGoose](../README.es.md)
