# Brief: videos cortos para aprender inglés (TikTok, 9:16)

## Objetivo
Videos de vocabulario en inglés para hispanohablantes. Cada video enseña 3 o 4 palabras (formato corto) y termina con un CTA que pide escribir una oración en comentarios usando una de esas palabras. Solo se generan archivos para revisión; no se publica nada.

Pipeline, configuración y verificación técnica: `app\README.md` (el contenido generado vive en `contenido\`, fuera de git).

## Especificaciones (todos los videos)
- Vertical 9:16 (1080x1920), 30 fps, MP4.
- Texto grande, legible sin sonido. Nada en el tercio inferior (y > 1280) ni en la columna derecha.
- Textos en inglés: palabra y oración de ejemplo. En español: traducción e instrucciones.
- Ningún texto sale de la pantalla ni de su tarjeta. Texto largo: se parte en líneas. No bajar la fuente de ~60 px para forzar una línea.
- Serie fija en el primer fotograma: "Inglés en 30 segundos" con el número del episodio.
- Mismos colores, tipografía, posición y sonido de transición en todos los episodios.
- Antes de renderizar, `--check` valida que nada se corte ni se encime. No se revisa el MP4 después.

## Formato corto (20 a 35 s)
1. **Gancho (0 a 3 s)**: frase que frena el scroll, con la palabra visible desde el primer fotograma. Voz de 3 s como máximo.
2. **Promesa (opcional)**: si se usa, máximo 2 s. La cuenta "PALABRA i DE n" ya dice cuántas palabras son, así que por defecto se omite.
3. **Palabras (5 a 25 s)**: por palabra, en este orden: palabra en inglés, pronunciación figurada, traducción y oración de ejemplo. Mismo orden en todas.
4. **CTA (últimos 5 a 8 s)**: una acción concreta en comentarios.

## Formato largo (65 a 90 s) — pendiente
Definido aquí, pero el renderizador actual solo produce el formato corto. Estructura: gancho, promesa de 5 o 6 palabras, bloques de palabra de 8 a 10 s (palabra sin traducción, pausa para adivinar 3 s, revelación, contexto), mini-reto con pausa de 4 s, resumen y CTA. Debe durar más de 60 s y tener un giro visual o de audio cada 10 a 15 s, sin repetir la misma transición dos veces seguidas.

## Voz
- Por defecto: edge-tts (Microsoft Edge). Requiere internet.
- Kokoro solo si el usuario lo pide explícitamente (ver `app\README.md`).
- Antes de publicar un audio: escucharlo completo y verificar cada palabra de la ficha. Si una suena mal, regenerar con ortografía fonética y dejar constancia en la respuesta final.
- No usar Google AI Studio ni otros motores sin autorización.

## Gancho
El gancho decide si el video se ve o se salta en los primeros 2 s. Una fórmula por video, sin repetir la del episodio anterior.

**Reglas (todas):**
1. **Primer fotograma útil**: la palabra y la frase de arriba ya están en pantalla en el cuadro 0. Nunca arrancar con logo, saludo ("Hola, hoy...") ni presentación.
2. **Brecha de curiosidad**: arriba va un problema o una duda; la respuesta no se da en el gancho, se da en el video. Prohibido el gancho que enseña la palabra completa ("Aprende to adopt").
3. **Concreto y personal**: hablarle al espectador ("Tú dices...", "Seguro la usas mal") con una situación reconocible, no un tema ("Hoy: mascotas").
4. **Corto**: frase de arriba de 6 palabras o menos; voz de 3 s como máximo y sin muletillas ("Oye", "Mira").
5. **Bucle abierto**: la línea de abajo (aparece cuando la voz la dice) deja una pregunta o un "pero" que obliga a seguir viendo. Si se promete algo ("la 3 casi nadie la sabe"), el video debe cumplirlo.
6. **Tensión o contraste**: error vs. forma correcta, lo que dices vs. lo que dice un nativo, o un reto con tiempo. Evitar afirmaciones neutras ("X es clave", "X es importante").

**Fórmulas (con plantilla):**
- **Error común**: "Dices '___'. Un nativo no." / "Si dices ___, te entienden mal." Mostrar el error en pantalla y la corrección aparece en el video.
- **Pregunta de desafío**: "¿Sabes qué significa ___? 3 segundos." La pausa es parte del gancho.
- **Afirmación fuerte**: "Esta palabra no significa lo que crees." / "El 'false friend' que todos usan mal." Solo si es verificable.
- **Frase cotidiana**: una expresión real que traducida literal no tiene sentido ("break the ice" no es romper hielo).
- **Antes y después**: "Hoy no la sabes. En 25 s sí."
- **Corte de tiempo**: "3 palabras en 25 segundos. Cronómetro ya." Funciona mejor con la barra de progreso del video.

**Ajustes por retención (investigación 2026):**
7. **Decisión en 1.5 a 3 s**: el algoritmo y el espectador deciden casi de inmediato. La frase, la palabra y la voz apuntan a la misma duda (imagen, voz y texto alineados); debe leerse en menos de 2 s y entenderse sin sonido.
8. **Más de la mitad sigue viendo en el segundo 3**: esa es la meta. Si la caída ocurre siempre en el mismo punto, revisar que la primera escena tras el gancho cumpla lo prometido.
9. **Aperturas prohibidas**: saludo, presentación, "hoy vamos a…", "¿sabías que…?", "¿alguna vez te has preguntado…?", preguntas de respuesta obvia y planos/títulos lentos. `--check` avisa y la IA las rechaza (`app/ganchos.py`).
10. **Contraste y datos concretos** rinden más que una pregunta neutra: "falso amigo" verificable, error de hispanohablante, número preciso ("3 palabras", "error #1"). Usar la afirmación contraria a la creencia común con moderación: si se abusa, el público deja de reaccionar.
11. **Probar de uno en uno**: cambiar solo el gancho entre variantes (mismo cuerpo) y compararlos a las 48-72 h por tiempo medio de visualización y finalización. Anotar la fórmula en `gancho_tipo` para poder comparar.

Ejemplos débiles (evitar): "Si tienes perro, leash es clave." (dato plano, sin tensión). Ejemplos fuertes: "¿Dices 'a dog's rope'? ✖ Nativo: ___" / "Tu perro tira de la correa. ¿Cómo lo dices en inglés?"

No debe prometer algo que el video no cumple.

## Dinamismo del video (lo aplica el renderizador)
- Palabra grande con rebote y sacudida en el gancho; entra alternando izquierda/derecha en cada palabra.
- Barra de progreso arriba, cortina naranja entre escenas, círculos de fondo en movimiento lento.
- "¿LA SABES?" mientras suena la palabra, antes de mostrar la pronunciación (invita a adivinar).
- Oración de ejemplo con resaltado palabra por palabra (karaoke) al ritmo de la voz.
- CTA con temporizador que se vacía durante la pausa y ticks de sonido.
- Cada 2 a 3 s algo cambia en pantalla (entra una tarjeta, cambia el color de una palabra, corte). Si se agregan escenas nuevas, mantener ese ritmo.

## CTA
**Principal (siempre uno): comentar.** Es la acción que más se mide y la que se puede responder. **Secundario (opcional, uno solo): guardar, seguir o like**, en una pastilla naranja corta con icono (`cta_secondary`). Máximo 2 peticiones y 8 s en toda la escena.

Reglas:
1. Pedir una respuesta corta: una oración, un hueco o una corrección.
2. Cualquier oración que el espectador deba completar, corregir o usar va en **inglés**, en pantalla y en la voz. Solo la instrucción va en español.
3. **Guardar**: dar una razón concreta ("Guárdalo y repásalo mañana"). Es el secundario por defecto en contenido educativo.
4. **Seguir**: ligarlo a la continuidad de la serie ("Mañana: 3 palabras de ___. Sigue la serie"). Nunca "sígueme" a secas.
5. **Like**: como votación ("Like si ya la sabías"), no como favor.
6. **Corregir a otros**: los modos `error` y `correct` son los que más respuestas generan. Para `correct`, el creador deja la oración dudosa como primer comentario fijado; en el video se avisa ("está en el primer comentario").
7. La recompensa debe ser algo que el creador sí puede cumplir: "Fijo la mejor corrección", "Leo las mejores en el próximo video". No prometer premios inexistentes.
8. Prohibido pedir a cambio de nada ("sígueme y te sigo", "dale like o..."), pedir que compartan a cambio de algo o etiquetar a alguien.
9. Rotar el modo de CTA y el secundario: ninguno igual al episodio anterior.
10. El recordatorio del secundario también aparece en la última palabra (si cabe), porque muchos se van antes del CTA.

Modos (`cta_mode`): `fill` (terminar frase con hueco y temporizador), `write` (escribir una oración), `error` (encontrar el error en una oración en inglés), `correct` (corregir la oración fijada).

## Contenido
- Palabras de uso real y frecuente. Evitar arcaísmos y jerga regional salvo que la ficha lo pida.
- Pronunciación figurada fiel al sonido real. Si hay duda, usar IPA y una descripción simple.
- Oraciones de ejemplo gramaticalmente correctas y naturales. Verificarlas antes de renderizar.
- No usar contenido, logos ni personas reales de otros creadores sin autorización.
- No afirmar datos que no se puedan verificar.
- Variar temas entre videos. Temas usados y palabras ya empleadas: ver `contenido\estado.json`.

## Ficha de entrada
```
formato: corto
tema: <tema>
palabras:
  - word: <palabra>
    pronunciacion: <figurada>
    traduccion: <español>
    ejemplo: "<oración en inglés>"
gancho_tipo: <fórmula> (opcional)
cta_tipo: <modo> (opcional)
```
Si la ficha no trae gancho o CTA, elegirlos según las reglas anteriores. Si no hay ficha, proponer palabras, gancho y CTA, verificarlos y presentarlos al usuario antes de publicar. Decirlo en la respuesta final.

## Entregables por video
1. MP4 9:16.
2. Texto del gancho y del CTA.
3. Verificación: duración dentro de rango, palabras y oraciones revisadas, márgenes respetados, pronunciación verificada o marcada como no verificada.

## Publicación (plan, no publicar)
- Ritmo: 3 reels por día. Los videos se organizan en carpetas por fecha de publicación en `C:\Users\User\Desktop\Videos\contenido\`, con 3 por carpeta y en orden de episodio. La primera carpeta es el día de inicio de la serie (24 de noviembre de 2026).
- Hashtags base en todos los videos: #aprendeingles, #inglesfacil, #ingles, #aprendeinglés.
- Hashtags por tema: viajes (#inglesparaviajar), trabajo (#inglesparatrabajo), vida diaria (#vocabularioeningles), estudios (#inglesparaestudiar). Serie: #inglesen30segundos.
- Máximo 5 hashtags por publicación. Antes de publicar, revisar en TikTok qué hashtags se usan en videos parecidos, porque las tendencias cambian.
- Los videos de `videos descartados` no se publican.

## Lo que no debe hacer
- No cambiar la estructura de bloques del formato.
- No inventar palabras o significados fuera de la ficha. Si hay un error evidente, señalarlo y no renderizar hasta corregirlo.
- No usar más de 4 palabras en el corto.
- No publicar nada.
- No usar CTA secundario sin razón o a cambio de nada (ver CTA).
