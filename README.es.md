<p align="center">
  <a href="README.md" title="English"><img src="docs/images/language-en.svg" width="86" alt="English"></a>
  <a href="README.ru.md" title="Русский"><img src="docs/images/language-ru.svg" width="92" alt="Русский"></a>
  <a href="README.uk.md" title="Українська"><img src="docs/images/language-uk.svg" width="115" alt="Українська"></a>
  <a href="README.de.md" title="Deutsch"><img src="docs/images/language-de.svg" width="84" alt="Deutsch"></a>
  <a href="README.pt-BR.md" title="Português (Brasil)"><img src="docs/images/language-pt-BR.svg" width="140" alt="Português (Brasil)"></a>
  <a href="README.es.md" title="Español"><img src="docs/images/language-es-active.svg" width="84" alt="Español"></a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/saygoose/dark.png">
  <img src="docs/images/saygoose/light.png" width="100%" alt="SayGoose. Your voice, in writing.">
</picture>

# SayGoose

<h3 align="center">Dictado gratuito y de código abierto para Windows</h3>

<p align="center">
  Empieza a hablar, cambia de ventana y suelta las teclas.<br>SayGoose transcribe la voz en tu equipo e inserta el texto donde esté el cursor.
</p>

<a href="https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe"><img width="218" src="docs/images/saygoose/download.png" alt="SayGoose 3.0.1 para Windows"></a>

[SayGoose 3.0.1 · Windows 10 / 11 x64 · 2.10 MiB](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) · [saygoose.com](https://saygoose.com) · [MIT](LICENSE)

<p align="center">
  <a href="#migration">Actualizar</a> &nbsp; · &nbsp;
  <a href="#start">Primeros pasos</a> &nbsp; · &nbsp;
  <a href="#keys">Atajos</a> &nbsp; · &nbsp;
  <a href="#models">Modelos</a> &nbsp; · &nbsp;
  <a href="#privacy">Privacidad</a> &nbsp; · &nbsp;
  <a href="docs/BUILD.es.md">Compilar desde el código fuente</a>
</p>

[![Prueba con voz sintética y reconocimiento local.](docs/media/SayGoose.gif)](docs/media/SayGoose.mp4)

Prueba con voz sintética y reconocimiento local. [MP4 · 9 s](docs/media/SayGoose.mp4)

[Comparar herramientas](docs/choose.es.md) · [Pruebas de rendimiento](docs/performance.es.md) · [Kit de prensa](docs/press/README.es.md) · [Enviar comentarios o informar de un error](https://github.com/corpsense/saygoose/issues/new/choose)

<a id="migration"></a>

## Actualizar una instalación existente

En la versión 2.10.0 abre **Settings → Updates → Check now**. Se conservan ajustes, historial, atajos, diccionario, fragmentos y modelos. Para renovar el acceso directo de Windows, cierra la aplicación desde la bandeja e instala SayGoose encima. Elige el modelo que ya tienes y deja desactivada la opción de aplicar el modo a la configuración actual.

El instalador para Windows no tiene firma Authenticode. La aplicación verifica la firma del manifiesto de actualización.

[SayGooseSetup.exe](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) · [SHA256SUMS.txt](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SHA256SUMS.txt) · [SayGoose-press.zip](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGoose-press.zip)

<a id="start"></a>

## Tu primer dictado

![Setup · Windows](docs/images/saygoose/setup.png)

1. [Descarga SayGooseSetup.exe](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe). Deja **High accuracy** con Whisper Turbo (unos 1,83 GB) o elige **Fast** con Tiny para equipos menos potentes (unos 283 MB). Pulsa **Install**.
2. Pulsa **Open SayGoose** y luego **Try dictating**. Ya puedes dictar sin conexión. SayGoose detecta automáticamente el idioma que hablas.
3. Abre el Bloc de notas, mantén pulsadas <kbd>Ctrl</kbd> + <kbd>Win</kbd>, di una frase y suelta las teclas. SayGoose inserta el texto para que lo revises antes de enviarlo.

Si el reconocimiento en la CPU tarda mucho, prueba **Fast**. Si no hay sonido, selecciona el micrófono en **Settings → Audio** y pruébalo.

El instalador descarga un modelo y componentes de Python.org, PyPI y Hugging Face. CUDA acelera el reconocimiento en tarjetas NVIDIA compatibles y añade unos 1,5 GB a la descarga. Si tienes dudas, déjalo desactivado. Ambos modos funcionan sin conexión en la CPU tras la instalación.

La interfaz está disponible en inglés y ruso. Para usar el ruso, elige **Русский** al instalar o en **Settings → General → Interface language** y guarda los cambios. Para dictar solo en inglés, elige **Settings → Dictation → Spoken language → English**.

<details>
<summary>Verificar el instalador con SHA-256</summary>

El instalador no tiene firma digital. Abre PowerShell en la carpeta de descargas y ejecuta el siguiente comando.

```powershell
Get-FileHash .\SayGooseSetup.exe -Algorithm SHA256
```

Valor SHA-256 esperado para la versión 3.0.1

```text
2F23AC628D1048B7AEAB0E10446A4A5106C19F95A8154692F2390B10F63AB897
```

Si el valor no coincide, no ejecutes el archivo. Descarga otra copia de este repositorio.

</details>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/dark-en.png">
  <img src="docs/images/light-en.png" alt="Pantalla de inicio de SayGoose con Whisper Turbo en la CPU" width="100%">
</picture>

<a id="keys"></a>

## Atajos para respuestas rápidas y notas largas

| Acción | Atajo predeterminado |
| :--- | :--- |
| Dictar una frase corta | Mantén pulsadas <kbd>Ctrl</kbd> + <kbd>Win</kbd> y suéltalas al terminar |
| Dictar sin mantener pulsadas las teclas | Pulsa <kbd>Ctrl</kbd> + <kbd>Win</kbd> dos veces seguidas rápidamente y una vez más para terminar |
| Iniciar o detener la grabación con una tecla | <kbd>F9</kbd> |
| Cancelar la grabación | <kbd>Esc</kbd> |
| Volver a insertar el último resultado | <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> |

<p align="center">
  <img src="docs/images/hands-free.png" width="264" alt="Indicador de dictado manos libres con temporizador y atajo">
</p>

**Elige el campo al terminar.** Empieza a dictar mientras lees un correo, cambia al chat, haz clic en el campo del mensaje y detén la grabación. Si no hay un campo activo, tienes 30 segundos desde el aviso para hacer clic en uno. Pulsa <kbd>Esc</kbd> para cancelar. Si el historial está activado, el texto seguirá en **History**.

## Dictar en la terminal

En **Windows Terminal** o en la **consola clásica de Windows**, activa la zona de entrada antes de detener la grabación. SayGoose escribe una línea sin pulsar Intro ni modificar el portapapeles. Revisa el comando antes de ejecutarlo.

En la terminal, los saltos de línea, las tabulaciones y los caracteres de control se convierten en espacios. El historial conserva el formato original. Evita dictar datos confidenciales. Windows puede confundir una petición de contraseña con una entrada normal.

## Novedades de la versión 3.0.1

Las frases de práctica no se guardan en el historial ni se pegan en otras aplicaciones, incluso si pulsas Tab para seleccionar un botón. El instalador usa una ruta temporal más corta para verificar los archivos.

## Novedades de la versión 3.0.0

- Se conservan los ajustes y los modelos.
- El ganso mueve el pico al hablar. Puedes desactivar la animación u ocultar el ganso.

![SayGoose · Widget](docs/images/widget-en.png)

## Personaliza SayGoose

| [Ajustes generales](docs/images/general-en.png) | [Atajos de teclado](docs/images/keys-en.png) |
| :---: | :---: |
| <img src="docs/images/general-en.png" alt="Inicio automático, bandeja, idioma y tema"> | <img src="docs/images/keys-en.png" alt="Personalización de atajos"> |

- **Atajos.** Haz clic en el campo, pulsa las teclas que quieras, suéltalas y guarda.
- **Audio.** Por defecto, SayGoose reduce el volumen de fondo un 50 % durante la grabación y lo restaura al detenerla.
- **Diccionario y fragmentos.** Añade nombres y términos frecuentes. Asocia una frase hablada breve a una respuesta más larga.
- **Segundo plano.** Inicia SayGoose al entrar en Windows y déjalo en la bandeja. El modo de ahorro de energía reduce el consumo en reposo.
- **Apariencia.** Elige el tema [claro](docs/images/light-en.png), [oscuro](docs/images/dark-en.png) o el del sistema.

<a id="models"></a>

## Dictar en inglés y ruso

Whisper conserva cada frase en el idioma hablado. En **Settings → Dictation**, elige **Auto · no translation** y deja activado **Detect language after pauses**. Al cambiar de idioma en una grabación, haz una pausa de algo más de un segundo entre frases. Los cambios a mitad de frase son más difíciles de detectar.

Al actualizar desde la versión 2.0.1 o anterior, el ajuste antiguo de ruso cambia una vez a Auto. Para fijar el idioma, vuelve a elegir inglés o ruso y guarda.

<details>
<summary>Mostrar ajustes de Whisper</summary>

![Detección automática del idioma en Whisper](docs/images/transcription-en.png)

</details>

## Elegir un modelo

| Modelo | Uso recomendado | Disponibilidad |
| :--- | :--- | :--- |
| **Whisper Tiny** | Más rápido, menos preciso al mezclar idiomas | Fast · 78 MB |
| **Whisper Small** | Dictado en varios idiomas | Opcional · 486 MB |
| **GigaAM v4** | Dictado en ruso en la CPU | Descarga opcional |
| **Whisper Turbo** | Dictado multilingüe | High accuracy · predeterminado · 1,62 GB |
| **Whisper Large v3** | Para equipos más potentes | Opcional · 3,09 GB |

En **Settings → Dictation**, elige un modelo local y pulsa **Download**. Todos funcionan sin conexión tras la descarga. Para acelerar Whisper en una GPU NVIDIA compatible, elige CUDA al instalar. Esto añade unos 1,5 GB.

## Actualizaciones automáticas

**¿Usas la versión 2.0.3 o anterior?** Cierra la aplicación desde la bandeja e [instala la versión 3.0.1](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) una vez para activar las actualizaciones automáticas.

Desde la versión 2.0.4, la aplicación instalada consulta GitHub al iniciar y una vez al día. SayGoose verifica una lista firmada y descarga en segundo plano solo los archivos modificados de la aplicación. La comprobación no envía grabaciones, transcripciones ni entradas del diccionario. El dictado local funciona sin conexión.

Cuando la actualización esté lista, elige **Quit** en la bandeja. Cerrar la ventana puede dejar SayGoose en ejecución. Al volver a abrirlo, la nueva versión conserva ajustes, historial, diccionario y modelos.

En **Settings → Updates**, desactiva **Install on quit** para recibir solo avisos. Desactiva **Check automatically** para detener las consultas en segundo plano. **Check now** siempre está disponible.

<details>
<summary>Mostrar ajustes de actualización</summary>

![Preferencias de actualización de SayGoose](docs/images/update-en.png)

</details>

<a id="privacy"></a>

## Privacidad y almacenamiento local

**Local only** está activado por defecto. SayGoose conserva el historial de texto 30 días y no guarda audio. Cambia ambas opciones en **Settings → Privacy**. Los modelos y datos de usuario se guardan en este equipo.

La transcripción y la edición en la nube son opcionales. Si las activas con tu propia clave de API de OpenAI, SayGoose enviará el audio o texto correspondiente a OpenAI. El Administrador de credenciales de Windows guarda la clave.

<details>
<summary>¿Qué hago si no aparece el texto?</summary>

Consulta **History** y comprueba que el campo sea editable. SayGoose limita la inserción en campos de contraseña y controles incompatibles. Mientras veas el aviso, haz clic en el campo deseado. Después puedes repetir el último dictado con <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd>.

</details>

---

[Descargar para Windows](https://github.com/corpsense/saygoose/releases/download/v3.0.1/SayGooseSetup.exe) · [Compilar desde el código fuente](docs/BUILD.es.md) · [Componentes de terceros](docs/COMPONENTS.es.md) · [Informar de un error](https://github.com/corpsense/saygoose/issues) · [English](README.md)

[Versiones anteriores](https://github.com/corpsense/saygoose/releases)
