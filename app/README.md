# App de reels (fases 1 a 4)

Formulario, vista previa y render del formato quiz aprobado (`_build\episodes\ep12_v2.json`,
`_build\preview\reel_12_prueba_v4_musica.mp4`). Los scripts de `_build` no se tocan.

## Instalar y abrir
```
cd C:\Users\User\Desktop\Videos\app
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
Se abre en el navegador. Tres pestañas:
1. **Formulario**: número, tema, gancho (quiz con 3 opciones), 3 o 4 palabras, CTA y secundario.
   "Guardar episodio" escribe `app\episodios\epNN.json`. En la barra lateral se abre cualquier
   episodio de `app\episodios\` o un `*_v2.json` de `_build\episodes\`.
2. **Vista previa**: el equivalente de `--check` (estado.json, zona segura y textos encimados) y el
   fotograma final de cada escena, sin audio.
3. **Render**: música sí/no. *Prueba* va a `_build\preview\` y no toca `estado.json`. *Final* va a la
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
6. **Calendario**: reparte los episodios guardados (`app\episodios`) que aún no son finales en días según
   «videos por día», fecha de inicio, días de la semana y las carpetas por fecha que ya existen. Se puede
   descargar como CSV (fecha, orden, archivo y descripción con los hashtags). El render *Final* usa el mismo calendario.
7. **Configuración**: serie (nombre, encabezado, hashtags), calendario (videos por día, que hoy son 3), voces y
   velocidades por idioma, música (activa por defecto, volumen, BPM), duraciones, colores, fuente y zona segura.
   Valida antes de guardar, muestra una vista previa del estilo con el episodio abierto y tiene
   «Restaurar valores originales». Todo queda en `config.json`.

## Fase 4: plantillas
En «1. Formulario» y en «4. Proponer con IA» eliges la **plantilla** (campo `plantilla` del JSON; sin él es `quiz`):
- **Quiz** (el aprobado, sin cambios).
- **Error común**: frase incorrecta con ✖ y hueco «Un nativo dice: ____»; la 1.ª palabra revela la forma correcta (`error.wrong`, `error.right`).
- **Verdadero o falso**: afirmación con botones VERDADERO / FALSO; la 1.ª palabra revela la respuesta (`vf.statement`, `vf.answer`).
- **Adivina con emojis**: 2 a 4 emojis y una pista; `hook_word` es una pista como `_ _ _ _`, nunca la palabra (`emojis.icons`, `emojis.pista`).
Todas conservan la cuenta regresiva, las palabras y el CTA. El lote (CSV: columnas `plantilla`, `error_mal`, `error_bien`,
`vf_frase`, `vf_respuesta`, `emojis`, `pista`; o JSON) las acepta. Para agregar otra, se añade su entrada en `plantillas.py`
y su cuerpo del gancho en `renderer\dibujo.py`.

## Línea de comandos
```
python -m renderer episodios\ep13.json --check
python -m renderer episodios\ep13.json --out prueba.mp4 --musica
python -m renderer episodios\ep13.json --final
```

## Código
- `renderer\`: port de `_build\render_reel_v2.py` sin estado global. `escenas.py` (JSON → escenas),
  `dibujo.py` (fotogramas y chequeo de layout), `audio.py` (voz con caché, efectos y música),
  `estado.py` (validación contra `_build\estado.json`), `__init__.py` (`check()` y `render()`).
- Colores, fuente, zona segura, voces, velocidades, duraciones, música y encabezado salen de
  `config.json` (ver `config.py`).
- `ia.py` (prompt, llamada a Claude Code, validación y reintento), `lote.py` (CSV/JSON → episodios),
  `plantillas.py` (registro de plantillas).
- Caché de voz: `_build\audio_epNN_app_<motor>\`, separada de la de los scripts originales.

## Pruebas
```
python -m unittest discover tests
```
