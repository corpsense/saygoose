<p align="center">
  <a href="README.md">English</a> &nbsp; <a href="README.ru.md">Русский</a> &nbsp; <a href="README.uk.md">Українська</a> &nbsp; <a href="README.de.md">Deutsch</a> &nbsp; <strong>Português</strong> &nbsp; <a href="README.es.md">Español</a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/press/saygoose-dark.svg">
    <img src="docs/press/saygoose-light.svg" width="290" alt="SayGoose">
  </picture>
</p>

<h1 align="center">Ditado gratuito para Windows</h1>

<p align="center">
  Segure <kbd>Ctrl</kbd> + <kbd>Win</kbd>, fale e solte as teclas para inserir o texto.<br>O SayGoose reconhece a fala no seu PC e funciona offline após a instalação.
</p>

<p align="center">
  <a href="https://github.com/corpsense/saygoose/releases/download/v3.0.4/SayGooseSetup.exe"><img src="docs/images/download-pt-BR.svg" width="222" alt="Baixar para Windows"></a>
</p>

<p align="center">
  Windows 10/11 x64 · <a href="https://github.com/corpsense/saygoose/releases/tag/v3.0.4">v3.0.4</a> · 2.15&nbsp;MiB<br>
  Instalador sem assinatura · <a href="#verify">SHA-256</a>
</p>

<p align="center">
  <a href="#start">Início&nbsp;rápido</a> &nbsp; <a href="#keys">Atalhos&nbsp;de&nbsp;teclado</a> &nbsp; <a href="#privacy">Privacidade</a> &nbsp; <a href="#migration">Atualizações</a>
</p>

<p align="center">
  <a href="https://saygoose.com/">
    <picture>
      <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/saygoose/SayGoose-README-en.png">
      <img src="docs/images/saygoose/SayGoose-README-en.gif" alt="Mantenha Ctrl + Win pressionado e dite uma frase. Ao soltar as teclas, a frase aparece nas notas." width="896">
    </picture>
  </a>
  <br>
  <sub>9&nbsp;s · Voz sintética e campo de texto simulado · <a href="docs/images/saygoose/SayGoose-README-en.png">Imagem&nbsp;estática</a></sub>
</p>

<a id="start"></a>

## Seu primeiro ditado

1. **Instale o SayGoose.** Escolha **Fast** (Tiny, cerca de 283 MB) para um PC mais lento ou **High accuracy** (Turbo, cerca de 1,83 GB) para maior precisão.
2. **Teste o microfone.** Abra **Try dictating**, diga algumas palavras e feche a janela de teste.
3. **Abra o Bloco de Notas.** Segure <kbd>Ctrl</kbd> + <kbd>Win</kbd>, diga “Nos vemos amanhã às dez” e solte as teclas. O SayGoose não pressiona Enter por você.

<a id="verify"></a>

<details>
<summary>Verificar o instalador com SHA-256</summary>

O instalador não tem assinatura digital do editor. O Windows pode exibir um aviso do SmartScreen. [SHA256SUMS.txt](https://github.com/corpsense/saygoose/releases/download/v3.0.4/SHA256SUMS.txt)

Abra o PowerShell na pasta de downloads e execute o comando abaixo.

```powershell
Get-FileHash .\SayGooseSetup.exe -Algorithm SHA256
```

Hash SHA-256 esperado para a versão 3.0.4

```text
1DBAD80E1846862CB11D83D31FDBCF1527D9E4E23925EDC0E1D0BBC313487C9D
```

Se o valor for diferente, não execute o arquivo. Baixe outra cópia deste repositório.

</details>

<details>
<summary>Instalação, idioma e áudio</summary>

Se o reconhecimento na CPU demorar muito, experimente **Fast**. Se não houver som, selecione o microfone em **Settings → Audio** e faça o teste.

O instalador baixa um modelo e componentes do Python.org, PyPI e Hugging Face. O CUDA acelera o reconhecimento em placas NVIDIA compatíveis e acrescenta cerca de 1,2 GB ao download. Na dúvida, deixe essa opção desativada. Depois da instalação, os dois modos funcionam offline na CPU.

A interface está disponível em inglês e russo. Para usar o russo, selecione **Русский** na instalação ou em **Settings → General → Interface language** e salve. Para ditar apenas em inglês, escolha **Settings → Dictation → Spoken language → English**.

</details>

<details>
<summary>Ditado de teste com voz sintética · 9 s</summary>

[![Ditado de teste com voz sintética](docs/media/SayGoose.gif)](docs/media/SayGoose.mp4)

[MP4](docs/media/SayGoose.mp4)

</details>

<a id="keys"></a>

## Atalhos de teclado

| Ação | Atalho padrão |
| :--- | :--- |
| Ditar | Segure <kbd>Ctrl</kbd> + <kbd>Win</kbd> |
| Mãos livres | Pressione <kbd>Ctrl</kbd> + <kbd>Win</kbd> duas vezes e mais uma para parar |
| Iniciar e parar | <kbd>F9</kbd> |
| Cancelar | <kbd>Esc</kbd> |
| Colar de novo | <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> |

Escolha o campo antes de soltar as teclas. Se aparecer um aviso, clique no campo em até 30 segundos. Pressione <kbd>Esc</kbd> para cancelar. O aviso exige uma tecla de cancelamento e não aparece no modo anônimo.

<details>
<summary>E se o texto não aparecer?</summary>

Consulte **History** e confira se o campo é editável. O SayGoose restringe a inserção em campos de senha e controles incompatíveis. Enquanto o aviso estiver visível, clique no campo desejado. Depois, use <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> para inserir o último ditado de novo.

</details>

<details>
<summary>Ditado no terminal</summary>

No **Windows Terminal** ou no **console clássico do Windows**, dê foco à área de entrada antes de parar a gravação. O SayGoose digita uma linha sem pressionar Enter nem alterar a área de transferência. Confira o comando antes de executá-lo.

No terminal, quebras de linha, tabulações e caracteres de controle viram espaços. O histórico mantém a formatação original. Evite ditar dados sigilosos. Para o Windows, um pedido de senha no terminal pode parecer uma entrada comum.

</details>

<a id="privacy"></a>

## Privacidade

**Local only** vem ativado. Por padrão, o SayGoose guarda o histórico de texto por 30 dias e não armazena áudio. Altere as duas opções em **Settings → Privacy**. Modelos e dados do usuário ficam neste computador.

Transcrição e edição na nuvem são opcionais. Se você ativá-las com sua própria chave de API da OpenAI, o SayGoose enviará o áudio ou texto correspondente à OpenAI. A chave fica no Gerenciador de Credenciais do Windows.

<a id="models"></a>

## Configurações e escolha do modelo

<details>
<summary>Escolha do modelo</summary>

- **Whisper Tiny** — Mais rápido, menos preciso ao misturar idiomas (Fast · 78 MB)
- **Whisper Small** — Ditado em vários idiomas (Opcional · 486 MB)
- **GigaAM v4** — Ditado em russo na CPU (Download opcional)
- **Whisper Turbo** — Ditado multilíngue (High accuracy · padrão · 1,62 GB)
- **Whisper Large v3** — Para PCs mais potentes (Opcional · 3,09 GB)

Em **Settings → Dictation**, escolha um modelo local e clique em **Download**. Cada modelo funciona offline após o download. Para acelerar o Whisper em uma GPU NVIDIA compatível, selecione CUDA na instalação. Isso adiciona cerca de 1,2 GB.

</details>

<details>
<summary>Ditado em inglês e russo</summary>

O Whisper mantém cada frase no idioma falado. Em **Settings → Dictation**, escolha **Auto · no translation** e mantenha **Detect language after pauses** ativado. Para mudar de idioma na mesma gravação, pause por pouco mais de um segundo entre frases. Mudanças no meio da frase são mais difíceis de detectar.

Ao atualizar da versão 2.0.1 ou anterior, a configuração antiga de russo muda uma vez para Auto. Para fixar o idioma, escolha inglês ou russo novamente e salve.

<details>
<summary>Mostrar configurações do Whisper</summary>

![Detecção automática de idioma do Whisper](docs/images/transcription-en.png)

</details>

</details>

<details>
<summary>Personalize o SayGoose</summary>

| [Configurações gerais](docs/images/general-en.png) | [Atalhos do teclado](docs/images/keys-en.png) |
| :---: | :---: |
| <img src="docs/images/general-en.png" alt="Início automático, bandeja, idioma e tema"> | <img src="docs/images/keys-en.png" alt="Personalização dos atalhos"> |

- **Atalhos.** Clique no campo, pressione as teclas desejadas, solte e salve.
- Em **Settings → Text → First letter of dictation**, escolha começar com maiúscula (padrão) ou minúscula para continuar uma frase.
- **Áudio.** Por padrão, o SayGoose reduz o volume de fundo em 50% durante a gravação e o restaura ao parar.
- **Dicionário e trechos.** Adicione nomes e termos frequentes. Associe uma frase curta falada a uma resposta longa.
- **Segundo plano.** Inicie o SayGoose ao entrar no Windows e deixe-o na bandeja. O modo de economia de energia reduz o consumo em repouso.
- **Aparência.** Escolha o tema [claro](docs/images/light-en.png), [escuro](docs/images/dark-en.png) ou do sistema.

</details>

<a id="migration"></a>

## Atualizações

**Novidades da versão 3.0.4**<br>
Corrigimos a inserção de texto nos chats do navegador e no console clássico do Windows. Se nenhum campo for detectado, você tem 30 segundos para clicar em um. [Todas as alterações](https://github.com/corpsense/saygoose/releases/tag/v3.0.4).

Se a verificação de atualizações falhar, saia do SayGoose pela bandeja do sistema e instale a nova versão sobre a atual. Selecione o modelo já instalado e deixe desmarcada a opção de aplicar o modo às configurações atuais.

<details>
<summary>Atualizações automáticas</summary>

**Usa a versão 2.0.3 ou anterior?** Encerre o aplicativo pela bandeja e instale a versão 3.0.4 uma vez para ativar as atualizações automáticas.

Desde a versão 2.0.4, o app instalado consulta o GitHub ao iniciar e uma vez por dia. O SayGoose verifica uma lista assinada e baixa em segundo plano só os arquivos alterados do app. A verificação não envia gravações, transcrições nem entradas do dicionário. O ditado local funciona offline.

Quando a atualização estiver pronta, escolha **Quit** na bandeja. Fechar a janela pode deixar o SayGoose em execução. Ao reabrir, a nova versão mantém configurações, histórico, dicionário e modelos.

Em **Settings → Updates**, desative **Install on quit** para receber só avisos. Desative **Check automatically** para interromper as consultas em segundo plano. **Check now** está sempre disponível.

<details>
<summary>Mostrar configurações de atualização</summary>

![Preferências de atualização do SayGoose](docs/images/update-en.png)

</details>

</details>

<details>
<summary>Novidades da versão 3.0.0</summary>

- As configurações e os modelos são mantidos.
- O ganso mexe o bico quando você fala. Você pode desativar a animação ou ocultar o ganso.

![SayGoose · Widget](docs/images/widget-en.png)

</details>

## Recursos

[saygoose.com](https://saygoose.com/) · [Comparar ferramentas](docs/choose.pt-BR.md) · [Testes de desempenho](docs/performance.pt-BR.md) · [Enviar feedback ou relatar um erro](https://github.com/corpsense/saygoose/issues/new/choose)

[Compilar o código-fonte](docs/BUILD.pt-BR.md) · [Componentes de terceiros](docs/COMPONENTS.pt-BR.md) · [MIT](LICENSE) · [Versões anteriores](https://github.com/corpsense/saygoose/releases)

[Kit de imprensa](docs/press/README.pt-BR.md) · [SayGoose-press.zip](https://github.com/corpsense/saygoose/releases/download/v3.0.4/SayGoose-press.zip)
