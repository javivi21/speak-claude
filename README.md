# speak-claude

Habla con Claude Code y que Claude te conteste hablando. Para Windows, con la voz y el dictado funcionando en tu propio ordenador.

- **Claude habla (`voz/`)**: al terminar cada respuesta, Claude lee en voz alta un resumen corto. Por defecto usa la voz gratuita de Microsoft Edge (`es-ES-AlvaroNeural`, necesita internet); sin conexión cae sola a Piper (local). Opcional: ElevenLabs.
- **Tú hablas (`dictado/`)**: el micrófono escucha, lo que dices aparece en la ventana de Claude mientras hablas (a trozos de unos 6 s) y se envía solo cuando acabas. Usa Whisper en tu GPU o en la CPU.

Los dos trabajan juntos: el dictado sabe cuándo habla Claude para no confundir su voz con la tuya.

> Proyecto independiente, no oficial. "Claude" es una marca de Anthropic.

## Instalar (casi todo es pulsar Enter)
1. Descarga el repo (botón verde **Code > Download ZIP**) y descomprímelo.
2. Haz doble clic en **`instalar.cmd`**.

El instalador hace solo lo siguiente:
- Instala Python 3.12 si no lo tienes.
- Instala la voz y el dictado, ffmpeg si falta, y descarga los modelos (unos 300 MB).
- Detecta si tienes tarjeta NVIDIA; si no, configura el dictado para CPU.
- Te pregunta si quieres **ElevenLabs** (por defecto no). Si dices que sí, abre la página de claves; tú creas la clave y la pegas, y el asistente te deja **escuchar varias voces** para que elijas con un número.
- Conecta Claude Code (añade el aviso de voz y el arranque automático, con copia de seguridad de tus archivos).
- Arranca la voz.

Después abre Claude Code y escribe cualquier cosa.

## Manejo diario
| Quiero | Hago |
|---|---|
| Pausar o reanudar el dictado | F9 |
| Cerrar el dictado | F10 dos veces seguidas |
| Silenciar a Claude sin apagarlo | Crear el archivo `voz\SILENCIO` (bórralo para reactivar) |
| Que Claude lea una respuesta entera | Pídeselo: "léemelo tal cual" |
| Cambiar la voz Edge o su tono | Editar `voz\edge.json` (`voz`, `tono`, p. ej. `"-6Hz"`; `"activo": false` vuelve a Piper) |
| Cambiar de voz de ElevenLabs | `voz\.venv\Scripts\python.exe voz\configurar_eleven.py` (con tu clave en la variable `ELEVENLABS_API_KEY`) |
| Parar todo | `voz\parar.ps1` y `dictado\parar.ps1` |

## ElevenLabs en dos minutos
1. El instalador abre https://elevenlabs.io/app/settings/api-keys.
2. Entra o crea tu cuenta gratis. Pulsa **Create API Key** y luego **Create**.
3. Copia la clave y pégala en el instalador (no se ve al pegarla).
4. Escucha las voces que van sonando y elige un número.

La clave se guarda solo en tu ordenador (`voz\.env`), nunca en el repo. El plan gratis tiene un límite mensual de créditos y, según ElevenLabs, no incluye licencia comercial; compruébalo en su web. Si te quedas sin créditos o falla la conexión, Claude vuelve solo a la voz gratuita.

## Privacidad
- El dictado procesa tu audio en tu ordenador. Para la voz, con Edge se envía a Microsoft (y con ElevenLabs a ElevenLabs) solo el texto que Claude va a decir; con Piper no sale nada.
- El dictado aprende tu huella de voz para ignorar a otras personas y el eco de Claude. Esos datos (`perfiles_voz.npz`, `muestras_voz/`) son biométricos, se quedan en tu equipo y están en `.gitignore`.

## Instalación manual
Requisitos: Windows 10/11, Python 3.12, micrófono. Mira `instalar.ps1`: cada paso está comentado. Para conectar Claude Code a mano, añade a `~/.claude/settings.json` un hook `Stop` que ejecute `voz/.venv/Scripts/python.exe voz/leer_ultima.py`, y pide en tu `CLAUDE.md` que Claude termine cada respuesta con una línea `VOZ: <resumen en una o dos frases>`.

## Desinstalar
Ejecuta `voz\parar.ps1` y `dictado\parar.ps1`, borra la carpeta y quita de `~/.claude/settings.json` las entradas que mencionan `leer_ultima.py` y `arrancar.ps1`, y de `~/.claude/CLAUDE.md` el bloque `speak-claude`. El instalador dejó copias `.bak-speak-claude` de esos dos archivos.

## Estado
Proyecto personal publicado tal cual: funciona a diario en el ordenador de su autor, pero no está probado en otros equipos. Si algo falla, abre un issue con el contenido de `dictado\dictado.log` y `voz\hook.log`. Las pruebas (`voz\pruebas.py`) paran y arrancan el servidor de voz y necesitan los modelos instalados.

## Créditos
Algunas ideas (filtro de eco por palabras, frases de espera, diagnóstico del silencio, detección de fin de turno) están inspiradas en otros proyectos de voz para asistentes; el código es propio. Voz Piper `es_ES-sharvard`, modelos Whisper (faster-whisper), Silero VAD y Smart Turn de sus autores, con sus licencias.

## Novedades (27-nov-2026)
- Voz Edge por defecto, con un servicio que se queda abierto (~1 s por frase) y sin los silencios largos que Edge mete tras cada punto.
- El dictado pega el texto mientras hablas (corte en una micro-pausa a los 6 s; ajustes `trozo_largo` y `trozo_maximo` en `dictado\config.json`).
- "Pausa rápida" apagada por defecto (`pausa_rapida`): con altavoces confundía el eco de Claude con tu voz y la paraba sin motivo. Si le hablas por encima, se sigue callando por el filtro de texto y huella.
- Detección de fin de turno más prudente (`segundos_turno_acabado` 1,8 s, `umbral_turno` 0,97) para no enviar frases a medias.

## Licencia
MIT. Ver [LICENSE](LICENSE).
