[English](BUILD.md) · [Русский](BUILD.ru.md) · [Українська](BUILD.uk.md) · [Deutsch](BUILD.de.md) · **Português (Brasil)** · [Español](BUILD.es.md)

# Compilar o SayGoose para Windows x64

Use Python 3.12 de 64 bits e o compilador C# do .NET Framework 4.x em `%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`. Execute os comandos a seguir no PowerShell a partir da raiz do repositório.

O instalador para Windows não tem assinatura Authenticode. O aplicativo verifica a assinatura do manifesto de atualização.

[SayGooseSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · [SHA256SUMS.txt](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SHA256SUMS.txt) · [SayGoose-press.zip](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGoose-press.zip)

```powershell
py -3.12 installer\build.py
Get-FileHash download\SayGooseSetup.exe -Algorithm SHA256
```

A compilação também gera uma cópia idêntica com o nome antigo para testes de compatibilidade. Apenas SayGooseSetup.exe é publicado.

A compilação sobrescreve `download\SayGooseSetup.exe`. Ao publicar uma versão, atualize o SHA-256 em todas as traduções do README e no original. Os carimbos de data e hora podem variar entre compilações.

## Como funciona a instalação

- [build.py](../installer/build.py) compila o [inicializador](../installer/Launcher.cs), reúne os arquivos listados explicitamente em `app/` e incorpora o pacote ao [instalador](../installer/Setup.cs).
- O instalador verifica o SHA-256 do Python integrado. [bootstrap.py](../installer/bootstrap.py) baixa os pacotes de [wheels.json](../installer/wheels.json), confere o SHA-256 e usa [runtime_layout.py](../installer/runtime_layout.py) para extrair Qt Widgets, SVG, traduções e plugins de plataforma do wheel da versão fixada do PySide6. As demais bibliotecas são instaladas offline a partir dos wheels baixados. A pasta temporária do pip é removida. Ao atualizar o PySide6, confira a estrutura do wheel e teste os dois modos de reconhecimento no instalador.
- O SayGoose verifica todos os arquivos do modelo (cinco para Whisper Turbo, quatro para Tiny) pela revisão fixada e pelos hashes SHA-256. O instalador inicia em inglês. Escolher russo define a interface do novo perfil. O SayGoose é instalado em `%LOCALAPPDATA%\Programs\FlowVoice`, com configurações e modelos em `%LOCALAPPDATA%\FlowVoice`. Encerre o SayGoose pela bandeja antes de reinstalar. A pasta anterior fica ao lado da nova com o sufixo `-previous`.

## Verificação

Execute o instalador básico em uma pasta temporária para testar o download de componentes e o carregamento do modelo. Atalhos e inicialização automática não mudam. O código de saída 0 indica sucesso.

```powershell
$check = Start-Process -FilePath .\download\SayGooseSetup.exe -ArgumentList '--verify' -WindowStyle Hidden -Wait -PassThru
$check.ExitCode
```

Desde a versão 2.3, o comando também verifica a desinstalação preservando os dados temporários do app. Para testar os dois modos de remoção, compile `installer/Maintenance.cs` e `tests/RemovalProbe.cs` juntos com csc.exe e execute o resultado. O teste não altera o Registro nem o armazenamento de credenciais.

Na CPU, use `--verify` para High accuracy com Turbo e `--verify-fast` para Fast. A reinstalação só aplica a predefinição ao perfil existente com consentimento explícito.

Para NVIDIA, passe `--verify-gpu` seguido do caminho de uma pasta existente do Whisper Tiny. O teste baixa as bibliotecas CUDA na instalação temporária e exige que o Tiny inicie com CUDA. Execute `tests/test_bootstrap.py` para verificar a recuperação após interrupção HTTP local e a rejeição de uma soma inválida.

Após instalar o SayGoose, teste o código-fonte com o interpretador e as dependências incluídas.

```powershell
$python = "$env:LOCALAPPDATA\Programs\FlowVoice\.tools\py\python.exe"
& $python -B -c "import sys,unittest; sys.path[:0]=['app','tests']; unittest.main(module=None,argv=['tests','test_flow','test_updates','test_bootstrap','test_goose'])"
```

Abra **Try dictating**. Teste segurar o atalho, pressioná-lo duas vezes, cancelar e inserir no Bloco de Notas. Desconecte a rede e repita com um modelo local baixado.

## Canal de atualizações

O app instalado obtém do GitHub uma [lista assinada de arquivos](../app/release.json). O [módulo de inicialização](../app/channel.py) estável verifica assinaturas Ed25519 e hashes SHA-256. Alterações no módulo, na chave, nos arquivos previstos ou nas dependências exigem um novo instalador. Ao distribuir um fork, use sua própria URL de canal e chave pública. Mantenha chaves privadas de assinatura fora do repositório.

[Voltar ao SayGoose](../README.pt-BR.md)
