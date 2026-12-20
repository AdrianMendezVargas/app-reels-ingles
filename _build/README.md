# Pipeline de render (Inglés en 30 segundos)

Un episodio = un JSON. No se edita código por episodio.

## Rutas
- Script: `_build\render_reel.py`
- Config por episodio: `_build\episodes\epNN.json`
- Estado de la serie (palabras, temas, ganchos y CTA usados; palabras descartadas): `_build\estado.json`. Se actualiza solo al renderizar el video final.
- Audio: `_build\audio_epNN_edge\` (o `_kokoro`), un `.wav` y un `.json` por clip. Caché por huella del texto: si cambia un texto o el motor, se regenera.
- Video final: carpeta padre de `_build` (`reel_NN_<palabras>.mp4`). Las rutas se calculan desde la ubicación del script.
- Videos descartados: carpeta `videos descartados\` junto a `_build`. No regenerar ni borrar sin preguntar.

## Config (`episodes\epNN.json`)
- `number` (texto, p. ej. `"13"`), `theme`, `out_name`, `gancho_tipo`.
- `hook_word`, `hook_pieces` (lista de `[idioma, texto]`, idioma `"en"` o `"es"`), `hook_screen` (dos líneas: superior e inferior).
- `promise_text`, `promise_screen` (título y subtítulo). **Opcionales**: si no van, no hay escena de promesa (valor por defecto). Si se usan, el título debe caber en una línea a 120 px: `"3 palabras"`, no `"Hoy: 3 palabras"`.
- Entrada de la palabra grande: rebote de 60% a ~105% y 100% en 0,4 s (gancho y cada palabra).
- `words`: lista de `{word, pron, trad, ex}`. Corto: 3 o 4 palabras.
- CTA `fill`: la voz lee `cta_screen_sentence` con una pausa de 2,5 s donde está `___`; nunca lee la palabra de respuesta (`cta_sentence_en` solo se usa en pantalla si aplica).
- `cta_mode`: `"fill"`, `"write"`, `"error"` o `"correct"`.
  - `fill`: `cta_instruction_es`, `cta_sentence_en`, `cta_screen_sentence` (con `___`), `cta_screen_hint`. La voz deja una pausa de 2,5 s en el hueco con temporizador.
  - `error`: igual que `fill` pero `cta_screen_sentence` es una oración en inglés **con un error** (sin `___`); la voz la lee y pausa 2,5 s.
  - `write`: solo `cta_instruction_es`. `correct`: solo `cta_instruction_es` (el texto en pantalla dice "está en el primer comentario").
  - Todos: `cta_footer`, `cta_reward`. Opcionales: `cta_title`, `cta_line_a`, `cta_line_b` (write/correct) para cambiar los textos.
- `cta_secondary` (opcional): `{"type": "save|follow|like", "text": "texto corto de pastilla", "voice": "frase hablada opcional"}`. Pastilla naranja con icono arriba en el CTA (aparece cuando suena `voice`, o a los 2 s) y recordatorio en la última palabra si cabe bajo y 1280. La voz añade ~2 s al video: cuidar el total (20 a 35 s). Con TLS corporativo edge-tts puede fallar al generar audio nuevo; el caché evita regenerar.

## Flujo
1. Escribir `episodes\epNN.json`. Verificar oraciones y pronunciaciones.
2. `python -I render_reel.py episodes\epNN.json --check`. Valida estado y layout. Si falla, no renderiza: corregir el JSON.
3. `python -I render_reel.py episodes\epNN.json`. Genera audio, mezcla, y codifica el MP4.
4. Entregar. No se revisa el MP4 después de renderizar.

Opciones: `--engine kokoro` (solo si el usuario lo pide); `--out RUTA` (prueba; no actualiza `estado.json`).

## Validaciones automáticas
- Error (no renderiza): palabra ya usada, palabra descartada, número de palabras fuera de 3–4, textos encimados o fuera de la zona segura.
- Aviso: mismo tema, gancho o modo de CTA que el episodio anterior.
- Aviso: gancho con más de 3 s de voz.

## Voz
- Edge-tts (por defecto): inglés `en-US-ChristopherNeural`, español `es-MX-JorgeNeural`, `rate="+0%"`.
- Kokoro (`--engine kokoro`): servidor en `http://127.0.0.1:7860/` debe responder 200 antes de generar; si no, pedir al usuario que lo inicie. Voces `am_fenrir` (inglés) y `em_alex` (español), `speed=0.9`. Verificar la firma de `/generate_tts_with_logs` con `view_api` si el servidor cambió.
- Cada idioma en su propio clip. Nunca palabras en inglés dentro de un clip `es`: se leen mal. Ejemplo: `("en", "deadline")` como clip aparte dentro de la frase del CTA.
- El script recorta silencios, remuestrea a 24 000 Hz mono 16 bits y guarda un `.json` por clip.

## Diseño y tiempos (corto)
- Clips separados por 0,10 s; 0,25 s de cola. Mínimos por escena: gancho 2,6 s, promesa 2,0 s, palabra 5,5 s, CTA 5,0 s. Total objetivo: 27 a 30 s.
- Transición: silbido sintético de 0,32 s al inicio de cada escena + cortina naranja de 0,28 s (no en el gancho).
- Dinamismo: barra de progreso arriba; círculos de fondo en movimiento lento (`BG2`); gancho con onda de choque, sacudida y línea inferior que entra con la voz; palabras que entran alternando lado; "¿LA SABES?" antes de la pronunciación; ejemplo con resaltado palabra a palabra; CTA `fill` con barra-temporizador que se vacía en la pausa.
- Efectos de sonido sintéticos (volumen bajo): golpe grave al inicio del gancho, "ding" al mostrar la traducción, tick al mostrar el ejemplo, ticks por segundo y "ding" final en la pausa del CTA.
- Animaciones: el estado final (t grande) es el que valida `--check`. Al añadir animaciones usar `prog/back/slide` sin cambiar las posiciones finales.
- Colores: fondo `(255,244,224)`, texto `(31,41,55)`, acento `(255,107,53)`, gris `(107,114,128)`, tarjetas blancas radio 36. Tipografía Arial Bold.
- Encabezado: `INGLÉS EN 30 SEGUNDOS · #NN`, arriba.
- Orden de revelación: palabra → pronunciación → traducción → ejemplo.
- Zona segura: texto entre x 110 y 970, por encima de y 1280.

## Render
- Frames con PIL a ffmpeg (`imageio_ffmpeg`): `libx264 -crf 20 -preset medium -pix_fmt yuv420p`, audio `aac 160k`, `-movflags +faststart`.

## Verificación antes de entregar
1. `--check` sin errores.
2. Duración total y del gancho impresas por el script.
3. Audio no escuchable desde el agente: decirlo en la respuesta final y no dar la pronunciación por aprobada.

## Motores descartados
- Google Gemini TTS: cuota gratuita agotada. Google AI Studio y otros motores: no usar sin autorización.

## Historial
- En `estado.json`. Rotación: ningún gancho ni CTA se repite el episodio anterior; no reutilizar palabras previas ni descartadas.
