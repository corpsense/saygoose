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

> **Flow ahora se llama SayGoose.** [Flow → SayGoose](#migration)

<a href="https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe"><img width="218" src="docs/images/saygoose/download.png" alt="SayGoose 3.0.0 para Windows"></a>

[SayGoose 3.0.0 · Windows 10 / 11 x64 · 2.10 MiB](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · <code>saygoose.com</code> · [MIT](LICENSE)

<p align="center">
  <a href="#start">Primeros pasos</a> &nbsp; · &nbsp;
  <a href="#keys">Atajos</a> &nbsp; · &nbsp;
  <a href="#models">Modelos</a> &nbsp; · &nbsp;
  <a href="#privacy">Privacidad</a> &nbsp; · &nbsp;
  <a href="docs/BUILD.es.md">Compilar desde el código fuente</a>
</p>

[![Prueba con voz sintética y reconocimiento local.](docs/media/SayGoose.gif)](docs/media/SayGoose.mp4)

Prueba con voz sintética y reconocimiento local. [MP4 · 9 s](docs/media/SayGoose.mp4)

[Comparar herramientas](docs/choose.es.md) · [Pruebas de rendimiento](docs/performance.es.md) · [Kit de prensa](docs/press/README.es.md) · [Enviar comentarios o informar de un error](https://github.com/corpsense/whisper_local/issues/new/choose)

<a id="migration"></a>

## Flow ahora se llama SayGoose.

En Flow 2.10.0 abre **Settings → Updates → Check now**. Se conservan ajustes, historial, atajos, diccionario, fragmentos y modelos. Para renovar el acceso directo de Windows, cierra Flow desde la bandeja e instala SayGoose encima. Elige el modelo que ya tienes y deja desactivada la opción de aplicar el modo a la configuración actual.

Ambos nombres corresponden al mismo instalador sin firma Authenticode. La aplicación verifica la firma del manifiesto de actualización.

[SayGooseSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · [FlowSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/FlowSetup.exe) · [SHA256SUMS.txt](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SHA256SUMS.txt) · [SayGoose-press.zip](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGoose-press.zip)

<a id="start"></a>

## Tu primer dictado

![Setup · Windows](docs/images/saygoose/setup.png)

1. [Descarga SayGooseSetup.exe](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe). Deja **High accuracy** con Whisper Turbo (unos 1,83 GB) o elige **Fast** con Tiny para equipos menos potentes (unos 283 MB). Pulsa **Install**.
2. Pulsa **Open SayGoose** y luego **Try dictating**. Ya puedes dictar sin conexión. SayGoose detecta automáticamente el idioma que hablas.
3. Abre el Bloc de notas, mantén pulsadas <kbd>Ctrl</kbd> + <kbd>Win</kbd>, di una frase y suelta las teclas. SayGoose inserta el texto para que lo revises antes de enviarlo.

El instalador descarga un modelo y componentes de Python.org, PyPI y Hugging Face. CUDA acelera el reconocimiento en tarjetas NVIDIA compatibles y añade unos 1,5 GB a la descarga. Si tienes dudas, déjalo desactivado. Ambos modos funcionan sin conexión en la CPU tras la instalación.

La interfaz está disponible en inglés y ruso. Para usar el ruso, elige **Русский** al instalar o en **Settings → General → Interface language** y guarda los cambios. Para dictar solo en inglés, elige **Settings → Dictation → Spoken language → English**.

<details>
<summary>Verificar el instalador con SHA-256</summary>

El instalador no tiene firma digital. Abre PowerShell en la carpeta de descargas y ejecuta el siguiente comando.

```powershell
Get-FileHash .\SayGooseSetup.exe -Algorithm SHA256
```

Valor SHA-256 esperado para la versión 3.0.0

```text
C9679E3352D73F79941A0F9DE5EFD7171DA92EB8291B43607D67226163157D4F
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

## Novedades de la versión 3.0.0

- Flow ahora se llama SayGoose. Se conservan los ajustes y los modelos.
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

**¿Usas la versión 2.0.3 o anterior?** Cierra Flow desde la bandeja e [instala la versión 3.0.0](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) una vez para activar las actualizaciones automáticas.

Desde la versión 2.0.4, la aplicación instalada consulta GitHub al iniciar y una vez al día. SayGoose verifica una lista firmada y descarga en segundo plano solo los archivos modificados de la aplicación. La comprobación no envía grabaciones, transcripciones ni entradas del diccionario. El dictado local funciona sin conexión.

Cuando la actualización esté lista, elige **Quit** en la bandeja. Cerrar la ventana puede dejar SayGoose en ejecución. Al volver a abrirlo, la nueva versión conserva ajustes, historial, diccionario y modelos.

En **Settings → Updates**, desactiva **Install on quit** para recibir solo avisos. Desactiva **Check automatically** para detener las consultas en segundo plano. **Check now** siempre está disponible.

<details>
<summary>Mostrar ajustes de actualización</summary>

![Preferencias de actualización de SayGoose](docs/images/update-en.png)

</details>

<a id="privacy"></a>

## Privacidad y almacenamiento local

**Local only** está activado por defecto. SayGoose conserva el historial de texto 30 días y no guarda audio. Cambia ambas opciones en **Settings → Privacy**. Los modelos y datos de usuario se guardan en `%LOCALAPPDATA%\FlowVoice`.

La transcripción y la edición en la nube son opcionales. Si las activas con tu propia clave de API de OpenAI, SayGoose enviará el audio o texto correspondiente a OpenAI. El Administrador de credenciales de Windows guarda la clave.

<details>
<summary>¿Qué hago si no aparece el texto?</summary>

Consulta **History** y comprueba que el campo sea editable. SayGoose limita la inserción en campos de contraseña y controles incompatibles. Mientras veas el aviso, haz clic en el campo deseado. Después puedes repetir el último dictado con <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F8</kbd>.

</details>

---

[Descargar para Windows](https://github.com/corpsense/whisper_local/releases/download/v3.0.0/SayGooseSetup.exe) · [Compilar desde el código fuente](docs/BUILD.es.md) · [Componentes de terceros](docs/COMPONENTS.es.md) · [Informar de un error](https://github.com/corpsense/whisper_local/issues) · [English](README.md)

<details>
<summary>Historial de Flow</summary>

## Novedades de la versión 2.10.0

- Los nuevos ajustes dan acceso directo a los atajos, el micrófono y el idioma de dictado. Prueba el micrófono junto al selector de dispositivos.
- Cada modelo tiene una breve descripción. Las opciones de hardware y memoria están en **Dictation → Advanced**.
- Comprueba el tamaño y la posición del widget antes de guardar. Usa ↑ y ↓ para cambiar de sección, Tab para entrar y Ctrl+S para guardar.
- La actualización conserva el modelo, los atajos, el diccionario y el historial. No hace falta volver a descargar el modelo.

## Novedades de la versión 2.9.1

- Ahora puedes asignar Ctrl + Alt o cualquier par de Ctrl, Alt, Shift y Win sin pulsar una tercera tecla.
- Mantén pulsada la combinación para dictar o púlsala dos veces para grabar en modo manos libres. Vuelve a pulsarla para terminar. Usa la tecla Alt izquierda para evitar conflictos con AltGr.

## Novedades de la versión 2.9.0

- Las nuevas instalaciones usan **High accuracy** con Whisper Turbo de forma predeterminada para el dictado multilingüe. Solo se descarga un modelo. Los equipos menos potentes pueden usar **Fast** con Tiny.
- Sin CUDA, Turbo se ejecuta en la CPU aunque también estén instalados Small o Tiny. El reconocimiento puede tardar varios segundos. La aceleración NVIDIA es opcional.
- Las actualizaciones respetan tu elección y no descargan modelos. Para cambiar desde Small, abre **Settings → Dictation → Speech model → Whisper Turbo**, pulsa **Download** si hace falta (unos 1,62 GB) y luego **Save**.

## Novedades de la versión 2.8.1

- Los ajustes de transcripción muestran el mismo modelo que la pantalla de inicio. Si Flow usa Small o Tiny automáticamente sin CUDA, una nota indica el modelo guardado.
- Al guardar otros ajustes se conserva tu preferencia. Para usar el modelo actual también con CUDA, selecciónalo en la lista y pulsa **Save**.
- Se ha eliminado el panel adicional de modos. Las opciones de instalación y la detección automática de idioma siguen igual.

## Novedades de la versión 2.8.0

- En esta versión, Mixed languages con Whisper Small pasó a ser la opción predeterminada. Fast usa Whisper Tiny en equipos menos potentes. Ambos detectan el idioma sin traducir.
- El instalador explica el tamaño de la descarga y cuándo conviene usar NVIDIA. CUDA viene desactivado.
- Las actualizaciones conservan los ajustes sin descargar modelos. Para cambiar, elige **Settings → Dictation → Speech model → Whisper Small**, **Download** si es necesario (486 MB) y **Save**.
- Sin CUDA, Auto da prioridad a Small frente a Tiny si está instalado en perfiles Turbo y Large v3. Se respeta la selección manual de CPU.
- Flow espera a que sueltes las teclas incluso tras una transcripción lenta.

## Novedades de la versión 2.7.1

- Flow comprueba las bibliotecas CUDA antes de usar la aceleración NVIDIA. Las instalaciones solo para CPU omiten la prueba de GPU incluso con una tarjeta NVIDIA.
- Sin CUDA, Auto usa Tiny si está instalado en perfiles antiguos de Turbo o Large v3, incluso con CUDA guardado. Se conserva el modelo preferido.
- Usa **Settings → Dictation → Advanced → Hardware → CPU** para ejecutar el modelo elegido en la CPU sin importar la velocidad. No hacen falta más descargas.

## Novedades de la versión 2.7.0

- El instalador y los perfiles nuevos se inician en inglés. Puedes elegir ruso al instalar o después en los ajustes.
- Tras la instalación (unos 283 MB), Whisper Tiny permite dictar en inglés sin conexión. GigaAM está disponible por separado para ruso.
- Las actualizaciones conservan el idioma y los modelos. Si usabas GigaAM, para dictar en inglés elige **Settings → Dictation → Whisper Tiny**, descarga el modelo y guarda los cambios.

## Novedades de la versión 2.6.1

- El instalador en línea admite `FlowSetup.exe --silent`. Cierra Flow desde la bandeja del sistema. Se instala la versión para CPU para el usuario actual sin abrir Flow.
- Windows muestra la versión y el editor. En instalaciones antiguas, ejecuta el nuevo instalador una vez.
- Nuevas pruebas de reconocimiento, material de prensa y formularios de comentarios.

## Novedades de la versión 2.6.0

- En **Settings → Shortcuts** puedes usar una tecla o combinación, incluidas letras, cifras, espacio, flechas, teclas de función y modificadoras. Windows reserva algunas teclas. Un atajo global puede bloquear la tecla en otras aplicaciones.
- Pulsa **×** junto a una acción y guarda. Puedes borrar los cuatro atajos. Quitar Cancel también desactiva Esc durante la grabación y la espera para insertar texto.
- Mantén pulsada solo Ctrl, Shift, Alt o Win unos 160 ms para dictar. Las demás acciones se activan al soltar. Se mantienen los gestos de pulsación larga y doble de Ctrl + Win.

## Novedades de la versión 2.5.0

- La versión instalada muestra una tarjeta de actualización encima de Incognito. **Update now** verifica los archivos, instala y reinicia Flow. Al cerrarla se oculta hasta el próximo inicio. La instalación al salir depende de tus ajustes.
- Flow marca Ctrl + Win como atajo para evitar que se abra por error el menú Inicio al soltar Win. Admite ambas teclas Win sin cambiar los ajustes de accesibilidad de Windows.

## Novedades de la versión 2.4.0

- Si no hay campo activo al parar, puedes elegirlo durante la transcripción. Si falla la inserción, Flow espera hasta 30 segundos a que hagas clic en un campo editable. Cambiar de ventana no basta.
- La inserción, Esc o un nuevo dictado terminan la espera. El historial sigue tus ajustes. Ni el modo incógnito ni las prácticas dejan texto pendiente. Pulsa Esc antes de introducir datos confidenciales en la terminal, ya que Windows puede no detectar las peticiones de contraseña.
- Flow reintenta la operación tras fallos temporales de accesibilidad de Windows y espera hasta tres segundos a que sueltes las teclas.

## Novedades de la versión 2.3.7

- El foco sigue la página de ajustes. Tab permite salir de campos multilínea. Las herramientas de accesibilidad de Windows reconocen el medidor del micrófono, el campo de clave de API y los editores.
- Flow libera los diálogos cerrados de historial, diccionario, fragmentos y perfiles de aplicaciones. Al abrirlo de nuevo, el aviso de la bandeja aparece en el idioma elegido.

## Novedades de la versión 2.3.6

Las nuevas instalaciones omiten herramientas de desarrollo de Qt y componentes de Qt Quick sin uso. En Windows x64, la aplicación sin modelos ocupó **452 MB antes del primer inicio**. Se descargan los mismos paquetes verificados. Las actualizaciones mantienen bibliotecas y modelos.

## Novedades de la versión 2.3.5

Flow repite una vez la solicitud de actualización interrumpida. Si GitHub entrega un archivo antiguo, Flow vuelve a solicitarlo con el SHA-256 del manifiesto firmado. Si vuelve a fallar la verificación, se mantiene la versión actual.

## Novedades de la versión 2.3.4

- Al volver a conectar el micrófono, usa **Settings → Audio → Refresh devices**. La selección se mantiene aunque la entrada no esté disponible. Salir de Audio detiene la prueba.
- Al suspender Windows se cancela el dictado. Al reanudar, usa el atajo para iniciar otro.
- Mientras está activo, Flow intenta restaurar el volumen de una salida desconectada hasta 15 segundos. Los cambios manuales tienen prioridad.

## Novedades de la versión 2.3.3

- Al trasladar el diccionario a otro equipo se conserva la prioridad de pronunciación. Si falla la exportación, el JSON anterior queda intacto.
- Al editar ya no se sobrescriben otras entradas o fragmentos sin avisar. Puedes confirmar la combinación al importar.
- Las sustituciones por aplicación admiten nombres como `Code.exe`. Una coma final ya no activa la regla con el contexto deshabilitado.

## Novedades de la versión 2.3.2

- Tras grabar, Flow vigila el campo elegido. Cambiar de campo en la misma ventana impide la inserción aunque vuelvas al original.
- Antes de restaurar el portapapeles se comprueba si hay contenido nuevo. Si hay una imagen o lista de archivos, los campos Edit multilínea de Windows con desplazamiento vertical reciben texto directamente. En otros campos incompatibles puede omitirse la inserción.
- El formato local protege la ortografía del diccionario, enlaces, correos y código en línea. Las frases negativas en ruso como «В пятницу нет в наличии бумаги» conservan la fecha.

## Novedades de la versión 2.3.1

Los enlaces largos y nombres de aplicaciones caben en el historial, diccionario y fragmentos. En ventanas estrechas solo se acorta la parte central del enlace en pantalla. El historial copia el texto completo.

Se corrigieron el guardado y la eliminación de la clave opcional de la API de OpenAI en el Administrador de credenciales de Windows. El dictado local funciona sin clave.

## Novedades de la versión 2.3

**Desinstalar desde Windows.** Cierra Flow desde la bandeja, abre Configuración → Aplicaciones, busca Flow y elige Desinstalar. Por defecto se conservan ajustes, historial, diccionario, clave de OpenAI y modelos. Para borrarlos también, marca la casilla y confirma de nuevo. Los demás archivos del usuario y las copias de instalaciones anteriores se conservan.

Desde la versión 2.3, el instalador registra la desinstalación en Windows. Si usaste la actualización integrada desde una versión anterior, ejecuta el nuevo instalador una vez.

## Novedades de la versión 2.2.1

- Flow escribe en bloques `contenteditable` de Chrome cuando Windows confirma que se pueden editar. Se mantienen los controles de contraseña, solo lectura y foco.
- En **Settings → Updates** puedes restaurar la versión anterior si Flow puede verificar los archivos antiguos en disco tras actualizar. Confirma y vuelve a abrir Flow. Se mantienen ajustes, historial, diccionario y modelos. La instalación automática queda desactivada hasta que vuelvas a activarla.

## Novedades de la versión 2.2

- **Settings → Dictation → Advanced → Check my PC** evalúa memoria, CUDA, idioma y modelos instalados sin descargar nada. Pulsa Apply, revisa y guarda los ajustes. Para inglés, usa Whisper.
- Activa el contexto de la aplicación en Privacy y elige Local rules en **AI processing**. En **Application rules**, usa una sola línea, omite el punto final automático o conserva solo diccionario y fragmentos. Las coincidencias exactas mantienen el formato.
- El instalador reintenta la descarga de partes interrumpidas de los paquetes en la misma sesión y comprueba el SHA-256. Se necesita internet.

## Novedades de la versión 2.1

- Practica frases cortas y dictado manos libres en dos pasos. El indicador muestra el atajo de parada configurado.
- Filtra las estadísticas de inicio por hoy, 7 días, 30 días o todo el historial.
- Activa **Game mode** desde la bandeja o en General. El indicador se actualiza hasta 15 veces por segundo. Tras 30 segundos de inactividad, Flow libera el modelo incluso en Always ready. El siguiente dictado puede tardar más.
- Activa **Incognito** en la barra lateral o la bandeja hasta desactivarlo o salir. Requiere un modelo local instalado. No usa la nube, el historial, el almacenamiento de audio ni la repetición. El texto se escribe en una línea sin portapapeles. **Si al parar no hay un campo válido activo, no se puede recuperar el texto.** El historial anterior sigue disponible. La aplicación de destino puede guardar el texto.

</details>
