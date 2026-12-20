# App de reels (fases 1 a 5)

## Código vs. contenido generado
El repo solo tiene **código** y documentación. Todo lo generado vive en una carpeta de contenido que git ignora:
`<repo>\contenido\` por defecto, o la que indiques con la variable de entorno `REELS_CONTENIDO`
(p. ej. `setx REELS_CONTENIDO D:\ReelsContenido`).
```
contenido\
  estado.json            historial de la serie (estado_<serie>.json para otras materias)
  episodios\             epNN.json guardados por la app
  audio\                 caché de voz por episodio
  preview\               renders de prueba
  2026-12-20\            carpetas por fecha con los videos finales
```
Los episodios de ejemplo (`app\ejemplos\`) sí van en git. Credenciales y tokens de TikTok siguen en `app\` (ignorados).
Los scripts antiguos de `_build` (render_reel*.py, make_reel*.py) se eliminaron: el render vive solo en `renderer\`.

**Primera vez tras clonar o actualizar:** si tienes archivos de antes, muévelos a la carpeta de contenido:
`_build\estado.json` → `estado.json`; `_build\episodes\*` y `app\episodios\*` → `episodios\`; `_build\audio_*` → `audio\`;
`_build\preview` → `preview\`; carpetas `AAAA-MM-DD` y `videos descartados` → raíz de la carpeta de contenido.
Si no existe, la app crea las carpetas al guardar o renderizar y empieza con un historial vacío.

Formulario, vista previa y render del formato quiz aprobado (`app\ejemplos\ep12_v2.json`).

## Instalar y abrir
```
cd C:\Users\User\Desktop\Videos\app
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
Se abre en el navegador. Tres pestañas:
1. **Formulario**: número, tema, gancho (quiz con 3 opciones), 3 o 4 palabras, CTA y secundario.
   "Guardar episodio" escribe `contenido\episodios\epNN.json`. En la barra lateral se abre cualquier
   episodio de `contenido\episodios\` o de los ejemplos de `app\ejemplos\`.
2. **Vista previa**: el equivalente de `--check` (estado.json, zona segura y textos encimados) y el
   fotograma final de cada escena, sin audio.
3. **Render**: música sí/no. *Prueba* va a `contenido\preview\` y no toca `estado.json`. *Final* va a la
   carpeta por fecha (calendario de `calendario.py`) y actualiza `estado.json`.

## Fase 2: IA y lote
4. **Proponer con IA**: tema (y opcionalmente gancho, CTA, 3 o 4 palabras) → propuesta validada con las reglas
   del Brief, `estado.json` y `check()`. «Pasar al formulario» la carga para editarla. Eliges **modelo** y
   **esfuerzo** en la pestaña; «Guardar como defecto» los guarda en `config.json` (`ia.modelo`, `ia.esfuerzo`).
5. **Lote**: sube un CSV (una fila por palabra, ver «Plantilla CSV de ejemplo») o un JSON (lista de episodios).
   Tabla de revisión (OK / avisos / ERROR), números consecutivos libres, opción «Completar con IA» y
   «Guardar y renderizar los aprobados» (prueba o final; el calendario asigna las carpetas).

La IA usa `claude -p` con tu suscripción; `ANTHROPIC_API_KEY` se quita del entorno de la llamada.
Si tu versión de `claude` usa otros nombres de opción, ajusta `ia.arg_modelo` / `ia.arg_esfuerzo` en `config.json`;
los modelos y esfuerzos de los selectores salen de `ia.modelos` / `ia.esfuerzos`.
`plantillas.py` es el registro de plantillas: la fase 4 agrega las nuevas ahí y la IA las ofrece.

## Fase 3: calendario, configuración y estilos
6. **Calendario**: reparte los episodios guardados (`contenido\episodios`) que aún no son finales en días según
   «videos por día», fecha de inicio, días de la semana y las carpetas por fecha que ya existen. Se puede
   descargar como CSV (fecha, orden, archivo y descripción con los hashtags). El render *Final* usa el mismo calendario.
7. **Configuración**: serie (nombre, encabezado, hashtags), calendario (videos por día, que hoy son 3), voces y
   velocidades por idioma, música (activa por defecto, volumen, BPM), duraciones, colores, fuente y zona segura.
   Valida antes de guardar, muestra una vista previa del estilo con el episodio abierto y tiene
   «Restaurar valores originales». Todo queda en `config.json`.

## Fase 4: plantillas
En «📝 Episodio» y en «🪄 Proponer con IA» eliges la **plantilla** (campo `plantilla` del JSON; sin él es `quiz`):
- **Quiz** (el aprobado, sin cambios).
- **Error común**: frase incorrecta con ✖ y hueco «Un nativo dice: ____»; la 1.ª palabra revela la forma correcta (`error.wrong`, `error.right`).
- **Verdadero o falso**: afirmación con botones VERDADERO / FALSO; la 1.ª palabra revela la respuesta (`vf.statement`, `vf.answer`).
- **Adivina con emojis**: 2 a 4 emojis y una pista; `hook_word` es una pista como `_ _ _ _`, nunca la palabra (`emojis.icons`, `emojis.pista`).
Todas conservan la cuenta regresiva, las palabras y el CTA. El lote (CSV: columnas `plantilla`, `error_mal`, `error_bien`,
`vf_frase`, `vf_respuesta`, `emojis`, `pista`; o JSON) las acepta. Para agregar otra, se añade su entrada en `plantillas.py`
y su cuerpo del gancho en `renderer\dibujo.py`.

## Fase 5: otros idiomas, otras materias y formato largo
- **Idioma que se enseña** (Configuración > Serie): inglés, francés, portugués, italiano, alemán, japonés o español
  (para otras materias). Cambia la voz del idioma que se enseña; en el código esa voz sigue llamándose `en`, y el público
  sigue siendo hispanohablante (traducciones e instrucciones en español). Ajusta tú el nombre de la serie, el encabezado y
  los hashtags, y la IA recibe la materia en el prompt.
- **Historial propio por serie** (`serie.estado`, p. ej. `estado_frances.json` (relativo a la carpeta de contenido)): así las palabras de otra materia
  no chocan con las de inglés. Sus episodios (`contenido\episodios\frances_epNN.json`) y su audio llevan el prefijo de la serie.
  Vacío = `estado.json` de la carpeta de contenido.
- **Formato largo (65-90 s)**: en «📝 Episodio» elige *Largo* (o `"formato": "largo"` en el JSON; en el lote, columnas
  `formato`, `reto_frase`, `reto_respuesta`). Estructura del Brief: gancho, promesa («5 palabras»), 5 o 6 bloques de
  palabra (se dice sin traducción, 3 s para adivinar con cuenta regresiva, revelación y ejemplo), mini-reto con 4 s,
  resumen y CTA. La transición (y su sonido) rota entre cortina, lateral y círculo, nunca igual dos veces seguidas.
  Funciona con las 4 plantillas de gancho. El render avisa si el total sale de `duraciones.largo_objetivo` (65-90 s) y
  `--check` avisa si las duraciones mínimas ya lo superan. Las duraciones nuevas (`palabra_larga`, `pausa_adivinar`,
  `pausa_reto`, `reto`, `resumen`, `promesa_larga`) se editan en Configuración.
- La IA acepta formato (corto/largo) y plantilla.

## Fase 6: enviar a TikTok como borrador

Pestaña **8. TikTok**. Sube el reel a tu bandeja de borradores de TikTok (Content Posting API, modo *upload*, alcance `video.upload`) y lo publicas tú desde el móvil. No necesita la auditoría de TikTok.

**Dos formas de Redirect URI (según la plataforma que elijas en el portal de TikTok):**
- **Desktop** (la más simple, sin GitHub Pages): registra `http://127.0.0.1:8765/callback/` (host localhost o 127.0.0.1 y puerto obligatorio). En la pestaña, «Autorizar con TikTok» abre el navegador y la app recibe la respuesta sola, con PKCE.
- **Web**: Redirect URI `https`, por ejemplo la de GitHub Pages (`docs/callback.html`), y pegas en la app la URL de vuelta.

**Lo que tienes que hacer tú una vez:**
1. Entra a developers.tiktok.com, crea una cuenta de desarrollador y una **app**.
2. Añade los productos **Login Kit** y **Content Posting API** (activa el alcance `video.upload`).
3. Registra una **Redirect URI con https** (TikTok no acepta `http://localhost`). Este repo ya trae las páginas en `docs/` (GitHub Pages, rama main, carpeta /docs): Redirect URI `https://adrianmendezvargas.github.io/app-reels-ingles/callback.html`, política de privacidad en `.../privacy.html`, términos en `.../terms.html` y sitio en `.../index.html`.
4. Mientras la app no esté auditada, agrega tu cuenta de TikTok como **usuario de prueba** (Sandbox / Target Users) para poder autorizarla.
5. Copia el **Client key** y el **Client secret** y pégalos en la pestaña (se guardan en `app/tiktok_credenciales.json`, ignorado por git) o ponlos en las variables `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` y `TIKTOK_REDIRECT_URI`.
6. En la pestaña: «Generar enlace», autoriza en TikTok y pega la URL a la que te redirige. La app guarda el token y lo renueva sola (el acceso dura 2 h, la autorización 180 días).

**Uso:** enviar un reel concreto, o «Enviar según el calendario»: manda los reels de las carpetas por fecha de hoy o anteriores que aún no se enviaron (el registro queda en `app/tiktok_enviados.json`). Para hacerlo solo cada día, programa en el Programador de tareas de Windows `python tiktok.py enviar-hoy` en la carpeta `app`.

Límites de TikTok: 6 solicitudes por minuto (la app espera entre videos) y el enlace de subida vale 1 hora.

## Línea de comandos
```
python -m renderer ..\contenido\episodios\ep13.json --check
python -m renderer ..\contenido\episodios\ep13.json --out prueba.mp4 --musica
python -m renderer ..\contenido\episodios\ep13.json --final
```

## Código
- `renderer\`: render del formato aprobado, sin estado global. `escenas.py` (JSON → escenas),
  `dibujo.py` (fotogramas y chequeo de layout), `audio.py` (voz con caché, efectos y música),
  `estado.py` (validación contra `estado.json` de contenido), `__init__.py` (`check()` y `render()`).
- Colores, fuente, zona segura, voces, velocidades, duraciones, música y encabezado salen de
  `config.json` (ver `config.py`).
- `ia.py` (prompt, llamada a Claude Code, validación y reintento), `lote.py` (CSV/JSON → episodios),
  `plantillas.py` (registro de plantillas).
- Caché de voz: `contenido\audio\audio_epNN_app_<motor>\`.

## Pruebas
```
python -m unittest discover tests
```

## Descripción y hashtags

La IA propone, junto con cada episodio, una **descripción** (pie del video, sin hashtags) y de 5 a 8 **hashtags** recomendados
(campos `descripcion` y `hashtags` del JSON). Se muestran en un bloque que se copia con un clic, se guardan con el episodio y
van al CSV del calendario (columnas `descripcion`, con los hashtags al final, y `hashtags`). En «📝 Episodio» puedes editarlos o
pedir solo esto con «Sugerir descripción y hashtags con IA». Si un episodio no los trae, se usa el título de la serie y
los hashtags de «⚙️ Ajustes», como antes.
