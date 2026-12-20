# Plan: app para generar reels

## Objetivo
App local para mi PC, de un solo usuario, que genere reels verticales como la prueba aprobada
(`contenido\preview\reel_12_prueba_v4_musica.mp4`). El objetivo es mejorar la retención: antes la gente se iba a los 3 s.

## Decisiones
- Python + Streamlit (se abre en el navegador), en la carpeta `app\`.
- No modificar los videos existentes. (Los scripts antiguos de `_build` se eliminaron; el formato aprobado vive en `app\renderer` y `app\ejemplos\ep12_v2.json`.)
- IA: mi suscripción de Claude, llamando a Claude Code (`claude -p`). Sin clave de API
  (si existe `ANTHROPIC_API_KEY`, no usarla: se cobraría aparte).
- **Todo lo posible debe ser configurable** desde la app y guardarse en un archivo de configuración.

## Tres formas de crear contenido
1. La IA propone a partir de un tema y yo apruebo.
2. Lleno un formulario.
3. Subo un lote (CSV o JSON).

Las tres pasan por la misma revisión antes de generar.

## Primera versión
- Vista previa y edición antes de generar.
- Calendario de publicación: **cantidad de videos por día configurable** (hoy son 3), fecha de inicio,
  carpetas por fecha y orden de episodio.
- Configurable: colores y estilos, velocidad de voz por idioma (hoy inglés +0 %, español +10 %),
  voces, música sí/no y su volumen, duraciones, hashtags, nombre de la serie.
- Plantillas: quiz (actual), error común, verdadero o falso, adivina con emojis.
- Otras materias e idiomas además de inglés.
- Formato largo de 65-90 s (definido en `Brief.md`).
- Fuera de alcance: publicar en TikTok.

## Fases
1. Ordenar el renderizador; formulario, vista previa y render del quiz.
2. IA y carga por lotes.
3. Calendario, configuración y estilos.
4. Plantillas nuevas.
5. Otras materias y formato largo.

Cada fase debe quedar utilizable y la pruebo antes de seguir.

## Punto de partida
- `Brief.md`: reglas de contenido, gancho, CTA y zona segura.
- `app\README.md`: estructura, código vs. contenido y uso.
- `app\renderer\` + `app\ejemplos\ep12_v2.json`: formato aprobado.
  Música con `--musica`; exige `--out` y no actualiza `estado.json`.
- `contenido\estado.json`: palabras, ganchos y CTA ya usados.
- En la música del formato aprobado: el sonido de fondo lo genera el script. Si un video se publica
  con música de TikTok, generarlo sin `--musica`.
- La música se hizo configurable como opción; debe seguir siéndolo.
