"""Pruebas del renderizador (sin audio ni video). Desde la carpeta app:  python -m unittest discover tests"""
import copy
import json
import os
import sys
import unittest

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)

from config import DEFAULTS  # noqa: E402
from renderer import EpisodioError, check, nombre_archivo  # noqa: E402
from renderer.escenas import construir, normalizar  # noqa: E402

EP12 = os.path.join(os.path.dirname(APP), "_build", "episodes", "ep12_v2.json")
FUENTES_LINUX = ("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


def cfg():
    c = copy.deepcopy(DEFAULTS)
    if not os.path.exists(c["estilo"]["fuente"]) and os.path.exists(FUENTES_LINUX[0]):
        c["estilo"]["fuente"], c["estilo"]["fuente_emoji"] = FUENTES_LINUX
    return c


def ep12():
    with open(EP12, encoding="utf-8") as f:
        return json.load(f)


class TestRenderer(unittest.TestCase):
    def test_ep12_aprobado_pasa_el_check(self):
        r = check(ep12(), cfg(), frames=True, validar_estado=False)
        self.assertEqual(r.layout, [])
        self.assertEqual([lab for lab, _ in r.frames], ["hook", "palabra 1", "palabra 2", "palabra 3", "cta"])
        self.assertEqual(r.frames[0][1].size, (1080, 1920))

    def test_escenas_y_pausas_salen_de_la_config(self):
        c = cfg()
        c["duraciones"]["pausa_quiz"] = 2.0
        sc = construir(normalizar(ep12()), c)
        self.assertEqual(sc[0]["pieces"][-1], ("pause", "2.0"))
        self.assertEqual([s["kind"] for s in sc], ["hook", "word", "word", "word", "cta"])

    def test_fill_sin_hueco_es_error(self):
        ep = ep12()
        ep.update(cta_mode="fill", cta_screen_sentence="I crammed all night.", cta_screen_hint="pista")
        with self.assertRaises(EpisodioError):
            normalizar(ep)
        self.assertFalse(check(ep, cfg(), validar_estado=False).ok)

    def test_texto_fuera_de_zona_segura(self):
        ep = ep12()
        ep["words"][1]["ex"] = " ".join(["supercalifragilistic"] * 14)
        r = check(ep, cfg(), validar_estado=False)
        self.assertTrue(r.layout)

    def test_nombre_de_archivo(self):
        self.assertEqual(nombre_archivo(ep12()), "reel_12_cram_ace_skip.mp4")


if __name__ == "__main__":
    unittest.main()
