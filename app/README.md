# App de reels (fase 1)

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
- Caché de voz: `_build\audio_epNN_app_<motor>\`, separada de la de los scripts originales.

## Pruebas
```
python -m unittest discover tests
```
