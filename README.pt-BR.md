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

> **O Flow agora se chama SayGoose.** [Flow → SayGoose](#migration)

<a href="https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe"><img width="218" src="docs/images/saygoose/download.png" alt="SayGoose 3.0.0 para Windows"></a>

[SayGoose 3.0.0 · Windows 10 / 11 x64 · 2.10 MiB](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · <code>saygoose.com</code> · [MIT](LICENSE)

<p align="center">
  <a href="#start">Primeiros passos</a> &nbsp; · &nbsp;
  <a href="#keys">Atalhos</a> &nbsp; · &nbsp;
  <a href="#models">Modelos</a> &nbsp; · &nbsp;
  <a href="#privacy">Privacidade</a> &nbsp; · &nbsp;
  <a href="docs/BUILD.pt-BR.md">Compilar o código-fonte</a>
</p>

[![Demonstração com voz sintética e reconhecimento local.](docs/media/SayGoose.gif)](docs/media/SayGoose.mp4)

Demonstração com voz sintética e reconhecimento local. [MP4 · 9 s](docs/media/SayGoose.mp4)

[Comparar ferramentas](docs/choose.pt-BR.md) · [Testes de desempenho](docs/performance.pt-BR.md) · [Kit de imprensa](docs/press/README.pt-BR.md) · [Enviar feedback ou relatar um erro](https://github.com/corpsense/whisper_local/issues/new/choose)

<a id="migration"></a>

## O Flow agora se chama SayGoose.

No Flow 2.10.0, abra **Settings → Updates → Check now**. Seus ajustes, histórico, atalhos, dicionário, trechos e modelos são mantidos. Para atualizar o atalho do Windows, saia do Flow pela bandeja e instale o SayGoose por cima. Escolha o modelo já instalado e deixe desmarcada a opção de aplicar o modo aos ajustes atuais.

Os dois nomes correspondem ao mesmo instalador sem assinatura Authenticode. O aplicativo continua verificando a assinatura do manifesto de atualização.

[SayGooseSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · [FlowSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/FlowSetup.exe) · [SHA256SUMS.txt](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SHA256SUMS.txt) · [SayGoose-press.zip](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGoose-press.zip)

<a id="start"></a>

## Seu primeiro ditado

![Setup · Windows](docs/images/saygoose/setup.png)

1. [Baixe o SayGooseSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe). Mantenha **High accuracy** com Whisper Turbo (cerca de 1,83 GB) ou escolha **Fast** com Tiny para um PC mais lento (cerca de 283 MB). Clique em **Install**.
2. Clique em **Open SayGoose** e em **Try dictating**. Já dá para ditar offline. O SayGoose detecta automaticamente o idioma falado.
3. Abra o Bloco de Notas, segure <kbd>Ctrl</kbd> + <kbd>Win</kbd>, diga uma frase e solte as teclas. O SayGoose insere o texto para você revisar antes de enviar.

O instalador baixa um modelo e componentes do Python.org, PyPI e Hugging Face. O CUDA acelera o reconhecimento em placas NVIDIA compatíveis e acrescenta cerca de 1,5 GB ao download. Na dúvida, deixe essa opção desativada. Depois da instalação, os dois modos funcionam offline na CPU.

A interface está disponível em inglês e russo. Para usar o russo, selecione **Русский** na instalação ou em **Settings → General → Interface language** e salve. Para ditar apenas em inglês, escolha **Settings → Dictation → Spoken language → English**.

<details>
<summary>Verificar o instalador com SHA-256</summary>

O instalador não tem assinatura digital. Abra o PowerShell na pasta de downloads e execute o comando abaixo.

```powershell
Get-FileHash .\SayGooseSetup.exe -Algorithm SHA256
```

Hash SHA-256 esperado para a versão 3.0.0

```text
C9679E3352D73F79941A0F9DE5EFD7171DA92EB8291B43607D67226163157D4F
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

## Novidades da versão 3.0.0

- O Flow agora se chama SayGoose. As configurações e os modelos são mantidos.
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

**Usa a versão 2.0.3 ou anterior?** Encerre o Flow pela bandeja e [instale a versão 3.0.0](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) uma vez para ativar as atualizações automáticas.

Desde a versão 2.0.4, o app instalado consulta o GitHub ao iniciar e uma vez por dia. O SayGoose verifica uma lista assinada e baixa em segundo plano só os arquivos alterados do app. A verificação não envia gravações, transcrições nem entradas do dicionário. O ditado local funciona offline.

Quando a atualização estiver pronta, escolha **Quit** na bandeja. Fechar a janela pode deixar o SayGoose em execução. Ao reabrir, a nova versão mantém configurações, histórico, dicionário e modelos.

Em **Settings → Updates**, desative **Install on quit** para receber só avisos. Desative **Check automatically** para interromper as consultas em segundo plano. **Check now** está sempre disponível.

<details>
<summary>Mostrar configurações de atualização</summary>

![Preferências de atualização do SayGoose](docs/images/update-en.png)

</details>

<a id="privacy"></a>

## Privacidade e armazenamento local

**Local only** vem ativado. Por padrão, o SayGoose guarda o histórico de texto por 30 dias e não armazena áudio. Altere as duas opções em **Settings → Privacy**. Modelos e dados do usuário ficam em `%LOCALAPPDATA%\FlowVoice`.

Transcrição e edição na nuvem são opcionais. Se você ativá-las com sua própria chave de API da OpenAI, o SayGoose enviará o áudio ou texto correspondente à OpenAI. A chave fica no Gerenciador de Credenciais do Windows.

<details>
<summary>E se o texto não aparecer?</summary>

Consulte **History** e confira se o campo é editável. O SayGoose restringe a inserção em campos de senha e controles incompatíveis. Enquanto o aviso estiver visível, clique no campo desejado. Depois, use <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> para inserir o último ditado de novo.

</details>

---

[Baixar para Windows](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · [Compilar o código-fonte](docs/BUILD.pt-BR.md) · [Componentes de terceiros](docs/COMPONENTS.pt-BR.md) · [Relatar um erro](https://github.com/corpsense/whisper_local/issues) · [English](README.md)

<details>
<summary>Histórico do Flow</summary>

## Novidades da versão 2.10.0

- As novas configurações facilitam o acesso aos atalhos, ao microfone e ao idioma do ditado. Teste o microfone ao lado do seletor de dispositivos.
- Cada modelo tem uma breve descrição. As opções de hardware e memória ficam em **Dictation → Advanced**.
- Confira o tamanho e a posição do widget antes de salvar. Use ↑ e ↓ para trocar de seção, Tab para acessar os campos e Ctrl+S para salvar.
- A atualização mantém o modelo, os atalhos, o dicionário e o histórico. Não é preciso baixar o modelo novamente.

## Novidades da versão 2.9.1

- Agora você pode atribuir Ctrl + Alt ou qualquer par de Ctrl, Alt, Shift e Win sem precisar de uma terceira tecla.
- Segure a combinação para ditar ou pressione duas vezes para gravar sem segurar. Pressione mais uma vez para parar. Use a tecla Alt esquerda para evitar conflitos com AltGr.

## Novidades da versão 2.9.0

- Novas instalações usam **High accuracy** com Whisper Turbo por padrão para ditar em vários idiomas. Só um modelo é baixado. Para PCs mais lentos há **Fast** com Tiny.
- Sem CUDA, o Turbo instalado roda na CPU mesmo se houver Small ou Tiny. O reconhecimento pode levar alguns segundos. A aceleração NVIDIA é opcional.
- As atualizações mantêm sua escolha e não baixam modelos. Para trocar o Small, abra **Settings → Dictation → Speech model → Whisper Turbo**, clique em **Download** se necessário (cerca de 1,62 GB) e em **Save**.

## Novidades da versão 2.8.1

- As configurações de transcrição mostram o mesmo modelo da tela inicial. Se o Flow usar Small ou Tiny automaticamente sem CUDA, um aviso indica o modelo salvo.
- Salvar outras opções mantém sua preferência. Para usar o modelo atual também com CUDA, selecione-o na lista e clique em **Save**.
- Removemos o painel extra de modos. As opções de instalação e a detecção automática do idioma continuam iguais.

## Novidades da versão 2.8.0

- Nesta versão, Mixed languages com Whisper Small passou a ser o padrão. Fast usa Whisper Tiny para PCs mais lentos. Ambos detectam o idioma sem traduzir.
- O instalador explica o tamanho do download e quando a NVIDIA ajuda. CUDA vem desativado.
- As atualizações mantêm as preferências sem baixar modelos. Para trocar, escolha **Settings → Dictation → Speech model → Whisper Small**, **Download** se necessário (486 MB) e **Save**.
- Sem CUDA, o modo Auto prefere Small instalado a Tiny nos perfis Turbo e Large v3. A escolha manual de CPU é respeitada.
- O Flow aguarda a liberação das teclas mesmo após uma transcrição demorada.

## Novidades da versão 2.7.1

- O Flow verifica as bibliotecas CUDA antes de usar a aceleração NVIDIA. Instalações só com CPU pulam o teste da GPU mesmo com placa NVIDIA.
- Sem CUDA, Auto usa Tiny instalado para perfis antigos de Turbo ou Large v3, mesmo com CUDA salvo. A preferência de modelo é mantida.
- Use **Settings → Dictation → Advanced → Hardware → CPU** para rodar o modelo escolhido na CPU independentemente da velocidade. Não há downloads extras.

## Novidades da versão 2.7.0

- O instalador e os novos perfis iniciam em inglês. Escolha russo durante a instalação ou depois nas configurações.
- Após a instalação (cerca de 283 MB), o Whisper Tiny permite ditar offline em inglês. O GigaAM está disponível à parte para russo.
- As atualizações mantêm o idioma e os modelos. Se usava GigaAM, para ditar em inglês escolha **Settings → Dictation → Whisper Tiny**, baixe o modelo e salve.

## Novidades da versão 2.6.1

- O instalador online aceita `FlowSetup.exe --silent`. Antes, encerre o Flow pela bandeja do sistema. A versão para CPU é instalada para o usuário atual sem abrir o Flow.
- O Windows mostra versão e distribuidor. Em instalações antigas, execute o novo instalador uma vez.
- Novos testes de reconhecimento, materiais de imprensa e formulários de feedback.

## Novidades da versão 2.6.0

- Em **Settings → Shortcuts**, use uma tecla ou combinação, incluindo letras, números, espaço, setas, teclas de função e modificadoras. O Windows reserva algumas teclas. Um atalho global pode impedir o uso da tecla em outros apps.
- Clique em **×** ao lado da ação e salve. É possível limpar os quatro atalhos. Remover Cancel também desativa Esc durante a gravação e a espera pela inserção.
- Segure Ctrl, Shift, Alt ou Win isoladamente por cerca de 160 ms para ditar. Outras ações ocorrem ao soltar. Segurar ou pressionar Ctrl + Win duas vezes ainda funciona.

## Novidades da versão 2.5.0

- A versão instalada mostra um cartão de atualização acima de Incognito. **Update now** verifica os arquivos, instala e reinicia o Flow. Fechar oculta o aviso até a próxima abertura. A instalação ao sair segue suas preferências.
- O Flow identifica Ctrl + Win como atalho para reduzir aberturas acidentais do menu Iniciar ao soltar Win. Aceita as duas teclas Win sem alterar a acessibilidade do Windows.

## Novidades da versão 2.4.0

- Se não houver campo ativo ao parar, clique em um durante a transcrição. Se a inserção falhar, o Flow aguarda até 30 segundos por um clique em um campo editável. Só mudar de janela não basta.
- Inserir o texto, pressionar Esc ou iniciar outro ditado encerra a espera. O histórico segue suas preferências. O modo anônimo e a prática não enfileiram texto. Antes de digitar dados sigilosos no terminal, pressione Esc, pois o Windows pode não identificar pedidos de senha.
- O Flow tenta novamente após falhas temporárias de acessibilidade do Windows e aguarda até três segundos para que você solte as teclas.

## Novidades da versão 2.3.7

- O foco acompanha a página de configurações. Tab sai dos campos multilinha. As ferramentas de acessibilidade do Windows reconhecem o medidor do microfone, o campo da chave de API e os editores.
- O Flow libera os diálogos fechados de histórico, dicionário, trechos e perfis de apps. Ao abrir de novo, a dica da bandeja aparece no idioma escolhido.

## Novidades da versão 2.3.6

Novas instalações ignoram ferramentas de desenvolvimento Qt e componentes Qt Quick sem uso. No teste em Windows x64, o app sem modelos ocupou **452 MB antes da primeira execução**. O instalador baixa os mesmos pacotes verificados. Atualizações mantêm bibliotecas e modelos.

## Novidades da versão 2.3.5

O Flow repete uma vez a solicitação de atualização interrompida. Se o GitHub enviar um arquivo antigo, o Flow solicita outro usando o SHA-256 do manifesto assinado. Se a verificação falhar de novo, a versão atual continua ativa.

## Novidades da versão 2.3.4

- Reconectou o microfone? Use **Settings → Audio → Refresh devices**. A seleção é mantida mesmo com a entrada indisponível. Sair de Audio encerra o teste.
- Ao suspender o Windows, o ditado é cancelado. Use o atalho para iniciar outro ao voltar.
- Enquanto aberto, o Flow tenta restaurar o volume da saída desconectada por até 15 segundos. Ajustes manuais têm prioridade.

## Novidades da versão 2.3.3

- A transferência do dicionário para outro PC mantém a prioridade de pronúncia. Se a exportação falhar, o JSON anterior fica intacto.
- Editar não sobrescreve outras entradas ou trechos sem avisar. Ainda é possível confirmar a mesclagem na importação.
- Substituições por app aceitam nomes como `Code.exe`. Uma vírgula final não ativa mais a regra com o contexto do app desligado.

## Novidades da versão 2.3.2

- Após gravar, o Flow monitora o campo escolhido. Mudar de campo na mesma janela impede a inserção mesmo se você voltar ao original.
- O Flow verifica se há uma cópia mais recente antes de restaurar a área de transferência. Se houver imagem ou lista de arquivos, campos Edit multilinha do Windows com rolagem vertical recebem texto direto. Outros campos incompatíveis podem ficar sem texto.
- A formatação local preserva a grafia do dicionário, links, e-mails e código em linha. Frases negativas em russo como “В пятницу нет в наличии бумаги” mantêm a data.

## Novidades da versão 2.3.1

Links longos e nomes de apps cabem no histórico, dicionário e trechos. Em janelas estreitas, só a exibição encurta o meio do link. A cópia pelo histórico inclui o texto inteiro.

Corrigimos o armazenamento e a remoção da chave opcional da API da OpenAI no Gerenciador de Credenciais do Windows. O ditado local funciona sem chave.

## Novidades da versão 2.3

**Desinstalar pelo Windows.** Encerre o Flow pela bandeja, abra Configurações → Aplicativos, localize o Flow e escolha Desinstalar. Por padrão, configurações, histórico, dicionário, chave da OpenAI e modelos permanecem no PC. Para removê-los também, marque a opção e confirme de novo. Outros arquivos do usuário e backups de instalações anteriores são mantidos.

A partir da versão 2.3, o instalador registra a desinstalação no Windows. Se veio de uma versão anterior pela atualização interna, execute o novo instalador uma vez.

## Novidades da versão 2.2.1

- O Flow digita em blocos `contenteditable` do Chrome quando o Windows confirma a edição. As verificações de senha, somente leitura e foco continuam ativas.
- Em **Settings → Updates**, restaure a versão anterior se o Flow puder verificar os arquivos antigos no disco após a atualização. Confirme e reabra o Flow. Configurações, histórico, dicionário e modelos são mantidos. A instalação automática fica desativada até você reativá-la.

## Novidades da versão 2.2

- **Settings → Dictation → Advanced → Check my PC** avalia memória, CUDA, idioma e modelos instalados sem downloads. Clique em Apply, confira e salve. Para inglês, use Whisper.
- Ative o contexto do app em Privacy e escolha Local rules em **AI processing**. Em **Application rules**, use uma linha, omita o ponto final automático ou mantenha só dicionário e trechos. Correspondências exatas mantêm a formatação.
- O instalador baixa de novo partes interrompidas dos pacotes na mesma sessão e verifica o SHA-256. É preciso ter internet.

## Novidades da versão 2.1

- Pratique frases curtas e ditado sem segurar as teclas em duas etapas. O indicador mostra o atalho de parada configurado.
- Filtre as estatísticas iniciais por hoje, 7 dias, 30 dias ou todo o histórico.
- Ative **Game mode** na bandeja ou em General. O indicador usa até 15 quadros por segundo. Após 30 segundos sem uso, o Flow libera o modelo mesmo em Always ready. O próximo ditado pode demorar mais.
- Ative **Incognito** na barra lateral ou bandeja até desativar ou sair. É preciso ter um modelo local instalado. Não há nuvem, histórico, gravação em disco nem repetição. O texto vai direto ao campo em uma linha, sem área de transferência. **Se nenhum campo válido estiver ativo ao parar, não será possível recuperar o texto.** O histórico anterior continua disponível. O app de destino pode salvar o texto.

</details>
