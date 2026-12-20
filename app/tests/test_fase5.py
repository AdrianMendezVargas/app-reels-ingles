"""Pruebas de la fase 5: formato largo, idiomas y series con historial propio."""
import copy
import os
import sys
import tempfile
import unittest

import numpy as np

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)

import config as C  # noqa: E402
import lote  # noqa: E402
from plantillas import EJEMPLO_LARGO  # noqa: E402
from renderer import EpisodioError, check, estado  # noqa: E402
from renderer import audio  # noqa: E402
from renderer.base import SR  # noqa: E402
from renderer.escenas import construir, normalizar  # noqa: E402

LIB = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
DEJAVU = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def cfg():
    c = copy.deepcopy(C.DEFAULTS)
    if not os.path.exists(c["estilo"]["fuente"]) and os.path.exists(LIB):
        c["estilo"]["fuente"], c["estilo"]["fuente_emoji"] = LIB, DEJAVU
    return c


def largo():
    return copy.deepcopy(EJEMPLO_LARGO)


class TestLargo(unittest.TestCase):
    def test_escenas_del_formato_largo(self):
        sc = construir(normalizar(largo()), cfg())
        self.assertEqual([s["kind"] for s in sc],
                         ["hook", "promesa"] + ["word_l"] * 5 + ["reto", "resumen", "cta"])
        w = next(s for s in sc if s["kind"] == "word_l")
        self.assertEqual([p[0] for p in w["pieces"]], ["en", "pause", "es", "en"])   # sin traducción hasta la pausa
        self.assertEqual(float(w["pieces"][1][1]), 3.0)
        reto = next(s for s in sc if s["kind"] == "reto")
        self.assertEqual(float(next(p[1] for p in reto["pieces"] if p[0] == "pause")), 4.0)

    def test_transiciones_nunca_iguales_seguidas(self):
        sc = construir(normalizar(largo()), cfg())
        for a, b in zip(sc, sc[1:]):
            self.assertNotEqual(a["wipe"], b["wipe"])

    def test_corto_no_cambia(self):
        ep = copy.deepcopy(__import__("plantillas").EJEMPLO_QUIZ)
        sc = construir(normalizar(ep), cfg())
        self.assertEqual([s["kind"] for s in sc], ["hook", "word", "cta"])
        self.assertTrue(all("wipe" not in s for s in sc))

    def test_validaciones(self):
        ep = largo(); del ep["reto"]
        with self.assertRaises(EpisodioError):
            normalizar(ep)
        ep = largo(); ep["reto"]["sentence"] = "sin hueco"
        with self.assertRaises(EpisodioError):
            normalizar(ep)
        ep = largo(); ep["formato"] = "medio"
        with self.assertRaises(EpisodioError):
            normalizar(ep)

    def test_cantidad_de_palabras_segun_formato(self):
        e, _ = estado.validar(largo(), path="/no/existe.json")
        self.assertEqual(e, [])
        ep = largo(); ep["words"] = ep["words"][:3]
        self.assertTrue(any("formato largo" in m for m in estado.validar(ep, path="/no/existe.json")[0]))

    @unittest.skipUnless(os.path.exists(LIB) or os.path.exists(C.DEFAULTS["estilo"]["fuente"]), "sin fuente")
    def test_check_y_duracion_con_voz_simulada(self):
        c = cfg()
        r = check(largo(), c, frames=True, validar_estado=False)
        self.assertEqual((r.errores, r.layout), ([], []))
        self.assertEqual(len(r.frames), 10)
        ep = normalizar(largo())
        sc = construir(ep, c)
        rng = np.random.default_rng(1)
        clips = {}
        for s in sc:
            for lang, text in s["pieces"]:
                n = int(float(text) * SR) if lang == "pause" else int(SR * (0.35 + 0.08 * len(text.split())))
                clips[(lang, text)] = (0.0 if lang == "pause" else 0.2) * rng.standard_normal(n).astype(np.float32)
        total = audio.linea_de_tiempo(sc, clips, c, True)
        self.assertGreater(total, 60)
        self.assertLessEqual(total, 95)
        mezcla = audio.mezclar(sc, clips, total, c, True, log=lambda *_: None)
        self.assertGreater(len(mezcla), total * SR)


class TestIdiomasYSeries(unittest.TestCase):
    def test_aplicar_idioma(self):
        n = C.aplicar_idioma(C.DEFAULTS, "fr")
        self.assertEqual(n["serie"]["idioma_objetivo"], "fr")
        self.assertEqual(n["voz"]["voces"]["en"], "fr-FR-HenriNeural")
        self.assertEqual(n["voz"]["voces"]["es"], C.DEFAULTS["voz"]["voces"]["es"])
        self.assertEqual(C.DEFAULTS["voz"]["voces"]["en"], "en-US-ChristopherNeural")   # no muta el original
        with self.assertRaises(C.ConfigError):
            C.aplicar_idioma(C.DEFAULTS, "xx")

    def test_estado_propio_por_serie(self):
        c = cfg()
        try:
            self.assertEqual(estado.prefijo(), "")
            c["serie"]["estado"] = "_build/estado_frances.json"
            ruta = estado.configurar(c)
            self.assertTrue(ruta.endswith(os.path.join("_build", "estado_frances.json")))
            self.assertEqual(estado.prefijo(), "frances_")
            self.assertEqual(estado.cargar(), {"descartadas": [], "episodios": []})   # no lee el de inglés
            with tempfile.TemporaryDirectory() as d:
                open(os.path.join(d, "frances_ep03.json"), "w").close()
                open(os.path.join(d, "ep09.json"), "w").close()
                self.assertEqual(estado.siguiente_numero(carpetas=(d,)), "04")
        finally:
            estado.configurar(cfg())
        self.assertEqual(estado.prefijo(), "")

    def test_lote_csv_largo(self):
        csv_ = ("episodio,tema,word,pron,trad,ex,sit,emoji,formato,reto_frase,reto_respuesta\n"
                "1,casa,rent,r,alquiler,The rent is high.,s,🏠,largo,I pay the ___.,rent\n")
        ep = lote.leer_csv(csv_)[0]
        self.assertEqual(ep["formato"], "largo")
        self.assertEqual(ep["reto"]["answer"], "rent")


if __name__ == "__main__":
    unittest.main()


class TestPuntuacionSola(unittest.TestCase):
    def test_hueco_al_final_no_crea_pieza_de_puntuacion(self):
        ep = largo()
        ep["cta_mode"] = "fill"
        ep["cta_screen_sentence"] = "Every month I pay my ___."
        ep["cta_screen_hint"] = "completa"
        ep["reto"]["sentence"] = "I signed the ___."
        for s in construir(normalizar(ep), cfg()):
            for lang, texto in s["pieces"]:
                if lang != "pause":
                    self.assertTrue(any(c.isalnum() for c in texto), (s["kind"], texto))
