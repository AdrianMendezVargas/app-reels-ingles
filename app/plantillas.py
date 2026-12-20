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

PLANTILLAS: dict[str, dict] = {
    "quiz": {
        "nombre": "Quiz",
        "descripcion": "Gancho con pregunta de 3 opciones (la respuesta se revela con la primera palabra), "
                       "3 o 4 palabras (palabra, pronunciación figurada, traducción, oración, situación, emoji) y CTA.",
        "ejemplo": EJEMPLO_QUIZ,
        "disponible": True,
    },
}


def disponibles() -> list[str]:
    return [k for k, v in PLANTILLAS.items() if v.get("disponible")]
