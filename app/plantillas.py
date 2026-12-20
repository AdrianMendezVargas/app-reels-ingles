"""Registro de plantillas de reel.

La IA y la carga por lotes leen de aquí qué plantillas existen y qué formato JSON tiene cada una.
La fase 4 agrega entradas nuevas (error común, verdadero o falso, adivina con emojis) y la IA
las ofrece sin tocar el resto del código.
"""
from __future__ import annotations

GANCHOS = ["pregunta de desafío", "error común", "afirmación fuerte", "frase cotidiana",
           "antes y después", "corte de tiempo"]

EJEMPLO_QUIZ = {
    "number": "13", "theme": "casa", "gancho_tipo": "pregunta de desafío",
    "hook_word": "rent", "hook_emoji": "🏠",
    "hook_pieces": [["es", "¿Qué significa"], ["en", "rent"]],
    "quiz": {"question": "Cada mes le pagas esto a tu casero:", "options": ["La luz", "El alquiler", "El internet"], "answer": 1},
    "words": [{"word": "rent", "pron": "rent", "trad": "alquiler, renta",
               "ex": "The rent is due on the first of every month.", "sit": "Llega el día 1 del mes…", "emoji": "🏠"}],
    "cta_mode": "fill",
    "cta_instruction_es": "Completa esta frase en los comentarios con una de estas palabras:",
    "cta_screen_sentence": "Every month I pay my ___", "cta_screen_hint": "completa con una de estas palabras",
    "cta_footer": "rent · landlord · to move in", "cta_reward": "Comenta. Leo las mejores en el próximo video",
    "cta_secondary": {"type": "save", "text": "Guárdalo y repásalo mañana"},
}

EJEMPLO_ERROR = {
    "plantilla": "error_comun", "number": "14", "theme": "conversación", "gancho_tipo": "error común",
    "hook_word": "I am agree", "hook_emoji": "🙅",
    "hook_pieces": [["es", "Seguro dices"], ["en", "I am agree"], ["es", "Un nativo no"]],
    "hook_title": "Dices así. Un nativo no.",
    "error": {"wrong": "I am agree with you.", "right": "I agree with you."},
    "words": [{"word": "agree", "pron": "a-GRÍ", "trad": "estar de acuerdo", "ex": "I agree with you about the price.",
               "sit": "Tu amigo dice algo y piensas igual…", "emoji": "🤝"}],
    "cta_mode": "write",
    "cta_instruction_es": "Escribe en los comentarios una oración con una de estas palabras:",
    "cta_footer": "agree · disagree · opinion", "cta_reward": "Fijo la mejor corrección",
    "cta_secondary": {"type": "save", "text": "Guárdalo y repásalo"},
}

EJEMPLO_VF = {
    "plantilla": "verdadero_falso", "number": "15", "theme": "palabras engañosas", "gancho_tipo": "afirmación fuerte",
    "hook_word": "actually", "hook_emoji": "🤨",
    "hook_pieces": [["es", "¿Verdadero o falso?"], ["en", "actually"], ["es", "No significa actualmente"]],
    "hook_title": "¿Verdadero o falso?",
    "vf": {"statement": "«Actually» significa «actualmente».", "answer": False},
    "words": [{"word": "actually", "pron": "AK-chu-a-li", "trad": "en realidad (no «actualmente»)",
               "ex": "Actually, I live in Chicago.", "sit": "Corriges algo con educación…", "emoji": "🧐"}],
    "cta_mode": "write",
    "cta_instruction_es": "Escribe en los comentarios una oración con una de estas palabras:",
    "cta_footer": "actually · currently · in fact", "cta_reward": "Fijo la mejor corrección",
    "cta_secondary": {"type": "save", "text": "Guárdalo y repásalo"},
}

EJEMPLO_EMOJIS = {
    "plantilla": "emojis", "number": "16", "theme": "casa", "gancho_tipo": "pregunta de desafío",
    "hook_word": "_ _ _ _", "hook_emoji": "🤔",
    "hook_pieces": [["es", "Adivina la palabra en inglés"]],
    "hook_title": "Adivina la palabra",
    "emojis": {"icons": ["🏠", "💵", "📅"], "pista": "Se paga cada mes · 4 letras"},
    "words": [{"word": "rent", "pron": "rent", "trad": "alquiler, renta", "ex": "The rent is due on the first of every month.",
               "sit": "Llega el día 1 del mes…", "emoji": "🏠"}],
    "cta_mode": "write",
    "cta_instruction_es": "Escribe en los comentarios una oración con una de estas palabras:",
    "cta_footer": "rent · landlord · lease", "cta_reward": "Fijo la mejor corrección",
    "cta_secondary": {"type": "save", "text": "Guárdalo y repásalo"},
}

def _palabras_largo():
    datos = [("rent", "rent", "alquiler, renta", "The rent is due on the first of every month.", "Llega el día 1 del mes…", "🏠"),
             ("landlord", "LAND-lord", "casero, dueño", "Our landlord fixed the sink yesterday.", "Algo se rompe. Llamas al…", "🔧"),
             ("to move in", "tu MUV in", "mudarse a una casa", "We are going to move in next Saturday.", "Por fin, tu casa nueva:", "📦"),
             ("lease", "lis", "contrato de alquiler", "I signed a one-year lease.", "Antes de la llave, firmas el…", "📝"),
             ("deposit", "di-PA-sit", "depósito, fianza", "The deposit is one month's rent.", "Pagas esto al inicio:", "💵")]
    return [dict(zip(("word", "pron", "trad", "ex", "sit", "emoji"), d)) for d in datos]


EJEMPLO_LARGO = {
    **EJEMPLO_QUIZ, "formato": "largo", "number": "20",
    "promise_title": "5 palabras", "promise_sub": "para alquilar tu casa",
    "words": _palabras_largo(),
    "reto": {"sentence": "I signed the ___ before I got the keys.", "answer": "lease"},
    "cta_footer": "rent · landlord · lease · deposit",
}

PLANTILLAS: dict[str, dict] = {
    "quiz": {
        "nombre": "Quiz",
        "descripcion": "Gancho con pregunta de 3 opciones (la respuesta se revela con la primera palabra), "
                       "3 o 4 palabras (palabra, pronunciación figurada, traducción, oración, situación, emoji) y CTA.",
        "ejemplo": EJEMPLO_QUIZ,
        "disponible": True,
        "dato": "quiz",
    },
    "error_comun": {
        "nombre": "Error común",
        "descripcion": "El gancho muestra una frase que los hispanohablantes dicen mal (error.wrong, con ✖) y deja un hueco "
                       "para la forma de un nativo; la primera palabra revela la corrección (error.right). hook_word es la "
                       "parte incorrecta, corta. Después, 3 o 4 palabras y CTA como siempre.",
        "ejemplo": EJEMPLO_ERROR,
        "disponible": True,
        "dato": "error",
    },
    "verdadero_falso": {
        "nombre": "Verdadero o falso",
        "descripcion": "El gancho plantea una afirmación sobre una palabra (vf.statement, que sea verificable) con botones "
                       "VERDADERO / FALSO; la primera palabra revela la respuesta (vf.answer true o false). Úsala con "
                       "falsos amigos o creencias comunes.",
        "ejemplo": EJEMPLO_VF,
        "disponible": True,
        "dato": "vf",
    },
    "emojis": {
        "nombre": "Adivina con emojis",
        "descripcion": "El gancho muestra de 2 a 4 emojis (emojis.icons) que juntos sugieren la palabra y una pista "
                       "(emojis.pista, p. ej. número de letras). hook_word es una pista con guiones bajos ('_ _ _ _'), NUNCA la palabra. "
                       "La primera palabra del episodio es la respuesta.",
        "ejemplo": EJEMPLO_EMOJIS,
        "disponible": True,
        "dato": "emojis",
    },
}


def disponibles() -> list[str]:
    return [k for k, v in PLANTILLAS.items() if v.get("disponible")]
