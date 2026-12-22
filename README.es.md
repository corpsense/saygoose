<p align="center">
  <a href="README.md">English</a> &nbsp; <a href="README.ru.md">Русский</a> &nbsp; <a href="README.uk.md">Українська</a> &nbsp; <a href="README.de.md">Deutsch</a> &nbsp; <a href="README.pt-BR.md">Português</a> &nbsp; <strong>Español</strong>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/press/saygoose-dark.svg">
    <img src="docs/press/saygoose-light.svg" width="290" alt="SayGoose">
  </picture>
</p>

<h1 align="center">Dictado gratuito para Windows</h1>

<p align="center">
  Mantén pulsadas <kbd>Ctrl</kbd> + <kbd>Win</kbd>, habla y suelta las teclas para insertar el texto.<br>SayGoose reconoce tu voz en tu PC y funciona sin conexión tras la instalación.
</p>

<p align="center">
  <a href="https://github.com/corpsense/saygoose/releases/download/v3.0.4/SayGooseSetup.exe"><img src="docs/images/download-es.svg" width="254" alt="Descargar para Windows"></a>
</p>

<p align="center">
  Windows 10/11 x64 · <a href="https://github.com/corpsense/saygoose/releases/tag/v3.0.4">v3.0.4</a> · 2.15&nbsp;MiB<br>
  Instalador sin firma · <a href="#verify">SHA-256</a>
</p>

<p align="center">
  <a href="#start">Inicio&nbsp;rápido</a> &nbsp; <a href="#keys">Atajos&nbsp;de&nbsp;teclado</a> &nbsp; <a href="#privacy">Privacidad</a> &nbsp; <a href="#migration">Actualizaciones</a>
</p>

<p align="center">
  <a href="https://saygoose.com/">
    <picture>
      <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/saygoose/SayGoose-README-en.png">
      <img src="docs/images/saygoose/SayGoose-README-en.gif" alt="Mantén pulsadas las teclas Ctrl + Win y dicta una frase. Al soltarlas, la frase aparece en las notas." width="896">
    </picture>
  </a>
  <br>
  <sub>9&nbsp;s · Voz sintética y campo de texto simulado · <a href="docs/images/saygoose/SayGoose-README-en.png">Imagen&nbsp;fija</a></sub>
</p>

<a id="start"></a>

## Tu primer dictado

1. **Instala SayGoose.** Elige **Fast** (Tiny, unos 283 MB) si tu equipo es lento o **High accuracy** (Turbo, unos 1,83 GB) para mayor precisión.
2. **Prueba el micrófono.** Abre **Try dictating**, di unas palabras y cierra la ventana de prueba.
3. **Abre el Bloc de notas.** Mantén pulsadas <kbd>Ctrl</kbd> + <kbd>Win</kbd>, di «Nos vemos mañana a las diez» y suelta las teclas. SayGoose no pulsa Intro por ti.

<a id="verify"></a>

<details>
<summary>Verificar el instalador con SHA-256</summary>

El instalador no tiene firma digital del editor. Windows puede mostrar una advertencia de SmartScreen. [SHA256SUMS.txt](https://github.com/corpsense/saygoose/releases/download/v3.0.4/SHA256SUMS.txt)

Abre PowerShell en la carpeta de descargas y ejecuta el siguiente comando.

```powershell
Get-FileHash .\SayGooseSetup.exe -Algorithm SHA256
```

Valor SHA-256 esperado para la versión 3.0.4

```text
1DBAD80E1846862CB11D83D31FDBCF1527D9E4E23925EDC0E1D0BBC313487C9D
```

Si el valor no coincide, no ejecutes el archivo. Descarga otra copia de este repositorio.

</details>

<details>
<summary>Instalación, idioma y audio</summary>

Si el reconocimiento en la CPU tarda mucho, prueba **Fast**. Si no hay sonido, selecciona el micrófono en **Settings → Audio** y pruébalo.

El instalador descarga un modelo y componentes de Python.org, PyPI y Hugging Face. CUDA acelera el reconocimiento en tarjetas NVIDIA compatibles y añade unos 1,2 GB a la descarga. Si tienes dudas, déjalo desactivado. Ambos modos funcionan sin conexión en la CPU tras la instalación.

La interfaz está disponible en inglés y ruso. Para usar el ruso, elige **Русский** al instalar o en **Settings → General → Interface language** y guarda los cambios. Para dictar solo en inglés, elige **Settings → Dictation → Spoken language → English**.

</details>

<details>
<summary>Dictado de prueba con voz sintética · 9 s</summary>

[![Dictado de prueba con voz sintética](docs/media/SayGoose.gif)](docs/media/SayGoose.mp4)

[MP4](docs/media/SayGoose.mp4)

</details>

<a id="keys"></a>

## Atajos de teclado

| Acción | Atajo predeterminado |
| :--- | :--- |
| Dictar | Mantén <kbd>Ctrl</kbd> + <kbd>Win</kbd> |
| Manos libres | Pulsa <kbd>Ctrl</kbd> + <kbd>Win</kbd> dos veces y otra vez para parar |
| Iniciar o parar | <kbd>F9</kbd> |
| Cancelar | <kbd>Esc</kbd> |
| Volver a pegar | <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd> |

Elige el campo de texto antes de soltar las teclas. Si aparece un aviso, haz clic en el campo en un plazo de 30 segundos. Pulsa <kbd>Esc</kbd> para cancelar. El aviso requiere una tecla de cancelación y no está disponible en modo incógnito.

<details>
<summary>¿Qué hago si no aparece el texto?</summary>

Consulta **History** y comprueba que el campo sea editable. SayGoose limita la inserción en campos de contraseña y controles incompatibles. Mientras veas el aviso, haz clic en el campo deseado. Después puedes repetir el último dictado con <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd>.

</details>

<details>
<summary>Dictar en la terminal</summary>

En **Windows Terminal** o en la **consola clásica de Windows**, activa la zona de entrada antes de detener la grabación. SayGoose escribe una línea sin pulsar Intro ni modificar el portapapeles. Revisa el comando antes de ejecutarlo.

En la terminal, los saltos de línea, las tabulaciones y los caracteres de control se convierten en espacios. El historial conserva el formato original. Evita dictar datos confidenciales. Windows puede confundir una petición de contraseña con una entrada normal.

</details>

<a id="privacy"></a>

## Privacidad

**Local only** está activado por defecto. SayGoose conserva el historial de texto 30 días y no guarda audio. Cambia ambas opciones en **Settings → Privacy**. Los modelos y datos de usuario se guardan en este equipo.

La transcripción y la edición en la nube son opcionales. Si las activas con tu propia clave de API de OpenAI, SayGoose enviará el audio o texto correspondiente a OpenAI. El Administrador de credenciales de Windows guarda la clave.

<a id="models"></a>

## Ajustes y selección de modelo

<details>
<summary>Elegir un modelo</summary>

- **Whisper Tiny** — Más rápido, menos preciso al mezclar idiomas (Fast · 78 MB)
- **Whisper Small** — Dictado en varios idiomas (Opcional · 486 MB)
- **GigaAM v4** — Dictado en ruso en la CPU (Descarga opcional)
- **Whisper Turbo** — Dictado multilingüe (High accuracy · predeterminado · 1,62 GB)
- **Whisper Large v3** — Para equipos más potentes (Opcional · 3,09 GB)

En **Settings → Dictation**, elige un modelo local y pulsa **Download**. Todos funcionan sin conexión tras la descarga. Para acelerar Whisper en una GPU NVIDIA compatible, elige CUDA al instalar. Esto añade unos 1,2 GB.

</details>

<details>
<summary>Dictar en inglés y ruso</summary>

Whisper conserva cada frase en el idioma hablado. En **Settings → Dictation**, elige **Auto · no translation** y deja activado **Detect language after pauses**. Al cambiar de idioma en una grabación, haz una pausa de algo más de un segundo entre frases. Los cambios a mitad de frase son más difíciles de detectar.

Al actualizar desde la versión 2.0.1 o anterior, el ajuste antiguo de ruso cambia una vez a Auto. Para fijar el idioma, vuelve a elegir inglés o ruso y guarda.

<details>
<summary>Mostrar ajustes de Whisper</summary>

![Detección automática del idioma en Whisper](docs/images/transcription-en.png)

</details>

</details>

<details>
<summary>Personaliza SayGoose</summary>

| [Ajustes generales](docs/images/general-en.png) | [Atajos de teclado](docs/images/keys-en.png) |
| :---: | :---: |
| <img src="docs/images/general-en.png" alt="Inicio automático, bandeja, idioma y tema"> | <img src="docs/images/keys-en.png" alt="Personalización de atajos"> |

- **Atajos.** Haz clic en el campo, pulsa las teclas que quieras, suéltalas y guarda.
- En **Settings → Text → First letter of dictation**, elige mayúscula (por defecto) o minúscula para continuar una frase.
- **Audio.** Por defecto, SayGoose reduce el volumen de fondo un 50 % durante la grabación y lo restaura al detenerla.
- **Diccionario y fragmentos.** Añade nombres y términos frecuentes. Asocia una frase hablada breve a una respuesta más larga.
- **Segundo plano.** Inicia SayGoose al entrar en Windows y déjalo en la bandeja. El modo de ahorro de energía reduce el consumo en reposo.
- **Apariencia.** Elige el tema [claro](docs/images/light-en.png), [oscuro](docs/images/dark-en.png) o el del sistema.

</details>

<a id="migration"></a>

## Actualizaciones

**Novedades de la versión 3.0.4**<br>
Corregimos la inserción de texto en los chats del navegador y en la consola clásica de Windows. Si no se detecta un campo, tienes 30 segundos para hacer clic en uno. [Todos los cambios](https://github.com/corpsense/saygoose/releases/tag/v3.0.4).

Si falla la búsqueda de actualizaciones, cierra SayGoose desde la bandeja del sistema e instala la nueva versión sobre la actual. Selecciona tu modelo y deja desactivada la opción de aplicar el modo a los ajustes actuales.

<details>
<summary>Actualizaciones automáticas</summary>

**¿Usas la versión 2.0.3 o anterior?** Cierra la aplicación desde la bandeja e instala la versión 3.0.4 una vez para activar las actualizaciones automáticas.

Desde la versión 2.0.4, la aplicación instalada consulta GitHub al iniciar y una vez al día. SayGoose verifica una lista firmada y descarga en segundo plano solo los archivos modificados de la aplicación. La comprobación no envía grabaciones, transcripciones ni entradas del diccionario. El dictado local funciona sin conexión.

Cuando la actualización esté lista, elige **Quit** en la bandeja. Cerrar la ventana puede dejar SayGoose en ejecución. Al volver a abrirlo, la nueva versión conserva ajustes, historial, diccionario y modelos.

En **Settings → Updates**, desactiva **Install on quit** para recibir solo avisos. Desactiva **Check automatically** para detener las consultas en segundo plano. **Check now** siempre está disponible.

<details>
<summary>Mostrar ajustes de actualización</summary>

![Preferencias de actualización de SayGoose](docs/images/update-en.png)

</details>

</details>

<details>
<summary>Novedades de la versión 3.0.0</summary>

- Se conservan los ajustes y los modelos.
- El ganso mueve el pico al hablar. Puedes desactivar la animación u ocultar el ganso.

![SayGoose · Widget](docs/images/widget-en.png)

</details>

## Recursos

[saygoose.com](https://saygoose.com/) · [Comparar herramientas](docs/choose.es.md) · [Pruebas de rendimiento](docs/performance.es.md) · [Enviar comentarios o informar de un error](https://github.com/corpsense/saygoose/issues/new/choose)

[Compilar desde el código fuente](docs/BUILD.es.md) · [Componentes de terceros](docs/COMPONENTS.es.md) · [MIT](LICENSE) · [Versiones anteriores](https://github.com/corpsense/saygoose/releases)

[Kit de prensa](docs/press/README.es.md) · [SayGoose-press.zip](https://github.com/corpsense/saygoose/releases/download/v3.0.4/SayGoose-press.zip)
