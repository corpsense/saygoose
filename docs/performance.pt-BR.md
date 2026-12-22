[English](performance.md) · [Русский](performance.ru.md) · [Українська](performance.uk.md) · [Deutsch](performance.de.md) · **Português (Brasil)** · [Español](performance.es.md)

# 3.0.3 · Tempo entre soltar as teclas e inserir o texto

22 de dezembro de 2026. Mediana de três testes por configuração com o modelo já carregado em um PC Windows (Ryzen 7 7700, RTX 3060). Usamos reconhecimento local e dois campos de teste, com simulação de microfone, mudança de foco e teclas de atalho. Ambas as versões receberam a mesma gravação sintética por modelo. Os resultados variam conforme o computador e a fala.

| Modelo | 3.0.2 (ms) | 3.0.3 (ms) |
|---|---:|---:|
| Whisper Tiny · CPU | 514 | 403 |
| Whisper Small · CPU | 2646 | 1622 |
| Whisper Turbo · CPU | 9012 | 4595 |
| Whisper Turbo · CUDA | 1023 | 729 |
| GigaAM v4 · CPU | 218 | 233 |

## Teste anterior · 2.6.0 · Reconhecimento de fala local

18 de dezembro de 2026. Windows x64, Ryzen 7 7700, 16 processadores lógicos. GigaAM v4 na CPU, perfil Balanced. Usamos os dez clipes mais curtos de 92 amostras locais de teste do FLEURS ru_ru. Cada clipe rodou em um novo processo com aquecimento, uma decodificação inicial e três repetições do mesmo áudio. O cache de arquivos do Windows não foi limpo.

| Métrica | p50 | p95 |
|---|---:|---:|
| Duração do clipe | 6,48 s | 7,15 s |
| Inicialização e aquecimento | 1 117 ms | 1 243 ms |
| Primeira decodificação | 142 ms | 154 ms |
| Após aquecimento, 30 amostras | 134 ms | 144 ms |
| Memória do processo após repetições | 400 MiB | 402 MiB |
| CPU durante decodificação contínua | 21,89% | 24,86% |

O psutil mediu o conjunto de trabalho final e o uso médio da CPU em três repetições, normalizado para 16 threads. Não inclui picos, tempo ocioso, interface, gravação pelo microfone nem inserção de texto.

As primeiras passagens tiveram 2,56% de erro por palavra e 0,52% por caractere pela distância de Levenshtein após normalizar maiúsculas, pontuação e a letra russa “ё”. A amostra pequena de clipes curtos não prevê a precisão em ditados gerais.

[Medições brutas sem áudio nem transcrições](measurements.json)

[Voltar ao SayGoose](../README.pt-BR.md)
