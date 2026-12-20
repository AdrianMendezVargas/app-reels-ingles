import config
import plantillas
from renderer.escenas import construir, normalizar


def test_punto_despues_del_hueco_no_va_a_la_voz():
    ep = {**plantillas.EJEMPLO_LARGO, "cta_screen_sentence": "Every month I pay my ___.",
          "reto": {"sentence": "Before the keys, I signed the ___.", "answer": "lease"}}
    escenas = construir(normalizar(ep), config.load_config())
    textos = [t for s in escenas for lang, t in s["pieces"] if lang != "pause"]
    assert all(any(c.isalnum() for c in t) for t in textos), textos
