[English](BUILD.md) · [Русский](BUILD.ru.md) · [Українська](BUILD.uk.md) · [Deutsch](BUILD.de.md) · [Português (Brasil)](BUILD.pt-BR.md) · **Español**

# Compilar SayGoose para Windows x64

Usa Python 3.12 de 64 bits y el compilador de C# de .NET Framework 4.x en `%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`. Ejecuta los siguientes comandos en PowerShell desde la raíz del repositorio.

El instalador para Windows no tiene firma Authenticode. La aplicación verifica la firma del manifiesto de actualización.

[SayGooseSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · [SHA256SUMS.txt](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SHA256SUMS.txt) · [SayGoose-press.zip](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGoose-press.zip)

```powershell
py -3.12 installer\build.py
Get-FileHash download\SayGooseSetup.exe -Algorithm SHA256
```

La compilación también genera una copia idéntica con el nombre anterior para pruebas de compatibilidad. Solo se publica SayGooseSetup.exe.

La compilación sobrescribe `download\SayGooseSetup.exe`. Al publicar una versión, actualiza el SHA-256 en todos los idiomas del README. Las marcas de tiempo pueden variar entre compilaciones.

## Cómo funciona la instalación

- [build.py](../installer/build.py) compila el [lanzador](../installer/Launcher.cs), reúne los archivos enumerados explícitamente en `app/` e integra el paquete en el [instalador](../installer/Setup.cs).
- El instalador verifica el SHA-256 de Python integrado. [bootstrap.py](../installer/bootstrap.py) descarga los paquetes de [wheels.json](../installer/wheels.json), comprueba los SHA-256 y usa [runtime_layout.py](../installer/runtime_layout.py) para extraer Qt Widgets, SVG, traducciones y complementos de plataforma del wheel de la versión fijada de PySide6. Las demás bibliotecas se instalan sin conexión desde los wheels descargados. Se elimina la carpeta temporal de pip. Al actualizar PySide6, revisa la estructura del wheel y prueba los dos modos de reconocimiento en el instalador.
- SayGoose verifica todos los archivos del modelo (cinco para Whisper Turbo, cuatro para Tiny) según una revisión fija y los valores SHA-256. El instalador se inicia en inglés. Elegir ruso define la interfaz del nuevo perfil. SayGoose se instala en `%LOCALAPPDATA%\Programs\FlowVoice` y guarda ajustes y modelos en `%LOCALAPPDATA%\FlowVoice`. Cierra SayGoose desde la bandeja antes de reinstalar. La carpeta anterior se conserva junto a la nueva con el sufijo `-previous`.

## Verificación

Ejecuta el instalador básico en una carpeta temporal para probar la descarga de componentes y la carga del modelo. Los accesos directos y el inicio automático no cambian. El código de salida 0 indica éxito.

```powershell
$check = Start-Process -FilePath .\download\SayGooseSetup.exe -ArgumentList '--verify' -WindowStyle Hidden -Wait -PassThru
$check.ExitCode
```

Desde la versión 2.3, el comando también prueba la desinstalación conservando los datos temporales de la aplicación. Para ambos modos de eliminación, compila `installer/Maintenance.cs` y `tests/RemovalProbe.cs` juntos con csc.exe y ejecuta el resultado. La prueba no altera el registro ni el almacén de credenciales.

En CPU, usa `--verify` para High accuracy con Turbo y `--verify-fast` para Fast. La reinstalación solo aplica el ajuste al perfil existente con consentimiento explícito.

Para NVIDIA, pasa `--verify-gpu` seguido de la ruta a una carpeta existente de Whisper Tiny. La prueba descarga las bibliotecas CUDA en la instalación temporal y exige que Tiny se inicie con CUDA. Ejecuta `tests/test_bootstrap.py` para comprobar la recuperación tras una interrupción HTTP local y el rechazo de una suma incorrecta.

Tras instalar SayGoose, prueba el código fuente con el intérprete y las dependencias incluidos.

```powershell
$python = "$env:LOCALAPPDATA\Programs\FlowVoice\.tools\py\python.exe"
& $python -B -c "import sys,unittest; sys.path[:0]=['app','tests']; unittest.main(module=None,argv=['tests','test_flow','test_updates','test_bootstrap','test_goose'])"
```

Abre **Try dictating**. Prueba la pulsación larga, la doble, la cancelación y la inserción en el Bloc de notas. Desconecta la red y repite con un modelo local descargado.

## Canal de actualizaciones

La aplicación instalada obtiene de GitHub una [lista de archivos firmada](../app/release.json). El [módulo de inicio](../app/channel.py) estable verifica firmas Ed25519 y hashes SHA-256. Los cambios de módulo, clave, conjunto de archivos o dependencias requieren un instalador nuevo. Al distribuir una bifurcación, usa tu propia URL de canal y clave pública. Guarda las claves privadas de firma fuera del repositorio.

[Volver a SayGoose](../README.es.md)
