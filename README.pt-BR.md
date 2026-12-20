<p align="center">
  <a href="README.md" title="English"><img src="docs/images/language-en.svg" width="86" alt="English"></a>
  <a href="README.ru.md" title="Русский"><img src="docs/images/language-ru.svg" width="92" alt="Русский"></a>
  <a href="README.uk.md" title="Українська"><img src="docs/images/language-uk.svg" width="115" alt="Українська"></a>
  <a href="README.de.md" title="Deutsch"><img src="docs/images/language-de.svg" width="84" alt="Deutsch"></a>
  <a href="README.pt-BR.md" title="Português (Brasil)"><img src="docs/images/language-pt-BR-active.svg" width="140" alt="Português (Brasil)"></a>
  <a href="README.es.md" title="Español"><img src="docs/images/language-es.svg" width="84" alt="Español"></a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/saygoose/dark.png">
  <img src="docs/images/saygoose/light.png" width="100%" alt="SayGoose. Your voice, in writing.">
</picture>

# SayGoose

<h3 align="center">Digitação por voz gratuita e de código aberto para Windows</h3>

<p align="center">
  Comece a falar, mude de janela e solte as teclas.<br>O SayGoose transcreve a fala no seu PC e insere o texto onde estiver o cursor.
</p>

<a href="https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe"><img width="218" src="docs/images/saygoose/download.png" alt="SayGoose 3.0.1 para Windows"></a>

[SayGoose 3.0.1 · Windows 10 / 11 x64 · 2.10 MiB](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) · [saygoose.com](https://saygoose.com) · [MIT](LICENSE)

<p align="center">
  <a href="#migration">Atualizar</a> &nbsp; · &nbsp;
  <a href="#start">Primeiros passos</a> &nbsp; · &nbsp;
  <a href="#keys">Atalhos</a> &nbsp; · &nbsp;
  <a href="#models">Modelos</a> &nbsp; · &nbsp;
  <a href="#privacy">Privacidade</a> &nbsp; · &nbsp;
  <a href="docs/BUILD.pt-BR.md">Compilar o código-fonte</a>
</p>

[![Demonstração com voz sintética e reconhecimento local.](docs/media/SayGoose.gif)](docs/media/SayGoose.mp4)

Demonstração com voz sintética e reconhecimento local. [MP4 · 9 s](docs/media/SayGoose.mp4)

[Comparar ferramentas](docs/choose.pt-BR.md) · [Testes de desempenho](docs/performance.pt-BR.md) · [Kit de imprensa](docs/press/README.pt-BR.md) · [Enviar feedback ou relatar um erro](https://github.com/corpsense/saygoose/issues/new/choose)

<a id="migration"></a>

## Atualizar uma instalação existente

Na versão 2.10.0, abra **Settings → Updates → Check now**. Seus ajustes, histórico, atalhos, dicionário, trechos e modelos são mantidos. Para atualizar o atalho do Windows, saia do aplicativo pela bandeja e instale o SayGoose por cima. Escolha o modelo já instalado e deixe desmarcada a opção de aplicar o modo aos ajustes atuais.

O instalador para Windows não tem assinatura Authenticode. O aplicativo verifica a assinatura do manifesto de atualização.

[SayGooseSetup.exe](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) · [SHA256SUMS.txt](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SHA256SUMS.txt) · [SayGoose-press.zip](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGoose-press.zip)

<a id="start"></a>

## Seu primeiro ditado

![Setup · Windows](docs/images/saygoose/setup.png)

1. [Baixe o SayGooseSetup.exe](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe). Mantenha **High accuracy** com Whisper Turbo (cerca de 1,83 GB) ou escolha **Fast** com Tiny para um PC mais lento (cerca de 283 MB). Clique em **Install**.
2. Clique em **Open SayGoose** e em **Try dictating**. Já dá para ditar offline. O SayGoose detecta automaticamente o idioma falado.
3. Abra o Bloco de Notas, segure <kbd>Ctrl</kbd> + <kbd>Win</kbd>, diga uma frase e solte as teclas. O SayGoose insere o texto para você revisar antes de enviar.

Se o reconhecimento na CPU demorar muito, experimente **Fast**. Se não houver som, selecione o microfone em **Settings → Audio** e faça o teste.

O instalador baixa um modelo e componentes do Python.org, PyPI e Hugging Face. O CUDA acelera o reconhecimento em placas NVIDIA compatíveis e acrescenta cerca de 1,5 GB ao download. Na dúvida, deixe essa opção desativada. Depois da instalação, os dois modos funcionam offline na CPU.

A interface está disponível em inglês e russo. Para usar o russo, selecione **Русский** na instalação ou em **Settings → General → Interface language** e salve. Para ditar apenas em inglês, escolha **Settings → Dictation → Spoken language → English**.

<details>
<summary>Verificar o instalador com SHA-256</summary>

O instalador não tem assinatura digital. Abra o PowerShell na pasta de downloads e execute o comando abaixo.

```powershell
Get-FileHash .\SayGooseSetup.exe -Algorithm SHA256
```

Hash SHA-256 esperado para a versão 3.0.1

```text
2F23AC628D1048B7AEAB0E10446A4A5106C19F95A8154692F2390B10F63AB897
```

Se o valor for diferente, não execute o arquivo. Baixe outra cópia deste repositório.

</details>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/dark-en.png">
  <img src="docs/images/light-en.png" alt="Tela inicial do SayGoose com Whisper Turbo na CPU" width="100%">
</picture>

<a id="keys"></a>

## Atalhos para respostas rápidas e notas longas

| Ação | Atalho padrão |
| :--- | :--- |
| Ditar uma frase curta | Segure <kbd>Ctrl</kbd> + <kbd>Win</kbd> e solte ao terminar |
| Ditar sem segurar as teclas | Pressione <kbd>Ctrl</kbd> + <kbd>Win</kbd> duas vezes seguidas rapidamente e mais uma vez para encerrar |
| Iniciar ou parar a gravação com uma tecla | <kbd>F9</kbd> |
| Cancelar a gravação | <kbd>Esc</kbd> |
| Inserir o último resultado de novo | <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> |

<p align="center">
  <img src="docs/images/hands-free.png" width="264" alt="Indicador de gravação sem segurar as teclas, com cronômetro e dica de atalho">
</p>

**Escolha o campo no final.** Comece a ditar enquanto lê um e-mail, mude para o chat, clique no campo da mensagem e pare a gravação. Se nenhum campo estiver ativo, clique no destino em até 30 segundos após o aviso. Pressione <kbd>Esc</kbd> para cancelar. Com o histórico ativado, o texto fica em **History**.

## Ditado no terminal

No **Windows Terminal** ou no **console clássico do Windows**, dê foco à área de entrada antes de parar a gravação. O SayGoose digita uma linha sem pressionar Enter nem alterar a área de transferência. Confira o comando antes de executá-lo.

No terminal, quebras de linha, tabulações e caracteres de controle viram espaços. O histórico mantém a formatação original. Evite ditar dados sigilosos. Para o Windows, um pedido de senha no terminal pode parecer uma entrada comum.

## Novidades da versão 3.0.1

As frases de teste não vão para o histórico nem para outros aplicativos, mesmo quando você usa Tab para selecionar um botão. O instalador usa um caminho temporário mais curto para verificar os arquivos.

## Novidades da versão 3.0.0

- As configurações e os modelos são mantidos.
- O ganso mexe o bico quando você fala. Você pode desativar a animação ou ocultar o ganso.

![SayGoose · Widget](docs/images/widget-en.png)

## Personalize o SayGoose

| [Configurações gerais](docs/images/general-en.png) | [Atalhos do teclado](docs/images/keys-en.png) |
| :---: | :---: |
| <img src="docs/images/general-en.png" alt="Início automático, bandeja, idioma e tema"> | <img src="docs/images/keys-en.png" alt="Personalização dos atalhos"> |

- **Atalhos.** Clique no campo, pressione as teclas desejadas, solte e salve.
- **Áudio.** Por padrão, o SayGoose reduz o volume de fundo em 50% durante a gravação e o restaura ao parar.
- **Dicionário e trechos.** Adicione nomes e termos frequentes. Associe uma frase curta falada a uma resposta longa.
- **Segundo plano.** Inicie o SayGoose ao entrar no Windows e deixe-o na bandeja. O modo de economia de energia reduz o consumo em repouso.
- **Aparência.** Escolha o tema [claro](docs/images/light-en.png), [escuro](docs/images/dark-en.png) ou do sistema.

<a id="models"></a>

## Ditado em inglês e russo

O Whisper mantém cada frase no idioma falado. Em **Settings → Dictation**, escolha **Auto · no translation** e mantenha **Detect language after pauses** ativado. Para mudar de idioma na mesma gravação, pause por pouco mais de um segundo entre frases. Mudanças no meio da frase são mais difíceis de detectar.

Ao atualizar da versão 2.0.1 ou anterior, a configuração antiga de russo muda uma vez para Auto. Para fixar o idioma, escolha inglês ou russo novamente e salve.

<details>
<summary>Mostrar configurações do Whisper</summary>

![Detecção automática de idioma do Whisper](docs/images/transcription-en.png)

</details>

## Escolha do modelo

| Modelo | Indicação | Disponibilidade |
| :--- | :--- | :--- |
| **Whisper Tiny** | Mais rápido, menos preciso ao misturar idiomas | Fast · 78 MB |
| **Whisper Small** | Ditado em vários idiomas | Opcional · 486 MB |
| **GigaAM v4** | Ditado em russo na CPU | Download opcional |
| **Whisper Turbo** | Ditado multilíngue | High accuracy · padrão · 1,62 GB |
| **Whisper Large v3** | Para PCs mais potentes | Opcional · 3,09 GB |

Em **Settings → Dictation**, escolha um modelo local e clique em **Download**. Cada modelo funciona offline após o download. Para acelerar o Whisper em uma GPU NVIDIA compatível, selecione CUDA na instalação. Isso adiciona cerca de 1,5 GB.

## Atualizações automáticas

**Usa a versão 2.0.3 ou anterior?** Encerre o aplicativo pela bandeja e [instale a versão 3.0.1](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) uma vez para ativar as atualizações automáticas.

Desde a versão 2.0.4, o app instalado consulta o GitHub ao iniciar e uma vez por dia. O SayGoose verifica uma lista assinada e baixa em segundo plano só os arquivos alterados do app. A verificação não envia gravações, transcrições nem entradas do dicionário. O ditado local funciona offline.

Quando a atualização estiver pronta, escolha **Quit** na bandeja. Fechar a janela pode deixar o SayGoose em execução. Ao reabrir, a nova versão mantém configurações, histórico, dicionário e modelos.

Em **Settings → Updates**, desative **Install on quit** para receber só avisos. Desative **Check automatically** para interromper as consultas em segundo plano. **Check now** está sempre disponível.

<details>
<summary>Mostrar configurações de atualização</summary>

![Preferências de atualização do SayGoose](docs/images/update-en.png)

</details>

<a id="privacy"></a>

## Privacidade e armazenamento local

**Local only** vem ativado. Por padrão, o SayGoose guarda o histórico de texto por 30 dias e não armazena áudio. Altere as duas opções em **Settings → Privacy**. Modelos e dados do usuário ficam neste computador.

Transcrição e edição na nuvem são opcionais. Se você ativá-las com sua própria chave de API da OpenAI, o SayGoose enviará o áudio ou texto correspondente à OpenAI. A chave fica no Gerenciador de Credenciais do Windows.

<details>
<summary>E se o texto não aparecer?</summary>

Consulte **History** e confira se o campo é editável. O SayGoose restringe a inserção em campos de senha e controles incompatíveis. Enquanto o aviso estiver visível, clique no campo desejado. Depois, use <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> para inserir o último ditado de novo.

</details>

---

[Baixar para Windows](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) · [Compilar o código-fonte](docs/BUILD.pt-BR.md) · [Componentes de terceiros](docs/COMPONENTS.pt-BR.md) · [Relatar um erro](https://github.com/corpsense/saygoose/issues) · [English](README.md)

[Versões anteriores](https://github.com/corpsense/saygoose/releases)
