"""Pruebas de las plantillas nuevas (fase 4)."""
import copy
import os
import sys
import unittest

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)

import lote  # noqa: E402
from config import DEFAULTS  # noqa: E402
from plantillas import PLANTILLAS, disponibles  # noqa: E402
from renderer import EpisodioError, check  # noqa: E402
from renderer.escenas import normalizar, texto_revelacion  # noqa: E402

LIB = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
DEJAVU = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def cfg():
    c = copy.deepcopy(DEFAULTS)
    if not os.path.exists(c["estilo"]["fuente"]) and os.path.exists(LIB):
        c["estilo"]["fuente"], c["estilo"]["fuente_emoji"] = LIB, DEJAVU
    return c


def ej(k):
    return copy.deepcopy(PLANTILLAS[k]["ejemplo"])


class TestPlantillas(unittest.TestCase):
    def test_todas_disponibles(self):
        self.assertEqual(disponibles(), ["quiz", "error_comun", "verdadero_falso", "emojis"])

    @unittest.skipUnless(os.path.exists(LIB) or os.path.exists(DEFAULTS["estilo"]["fuente"]), "sin fuente")
    def test_ejemplos_pasan_el_check(self):
        for k in disponibles():
            r = check(ej(k), cfg(), frames=True, validar_estado=False)
            self.assertEqual((r.errores, r.layout), ([], []), k)
            self.assertEqual(len(r.frames), 3, k)   # gancho, palabra, cta

    def test_datos_obligatorios_por_plantilla(self):
        for k, quitar in (("error_comun", "error"), ("verdadero_falso", "vf"), ("emojis", "emojis")):
            ep = ej(k)
            del ep[quitar]
            with self.assertRaises(EpisodioError, msg=k):
                normalizar(ep)

    def test_validaciones(self):
        ep = ej("error_comun"); ep["error"]["right"] = ep["error"]["wrong"]
        with self.assertRaises(EpisodioError):
            normalizar(ep)
        ep = ej("verdadero_falso"); ep["vf"]["answer"] = "no"
        with self.assertRaises(EpisodioError):
            normalizar(ep)
        ep = ej("emojis"); ep["emojis"]["icons"] = ["🏠"]
        with self.assertRaises(EpisodioError):
            normalizar(ep)
        ep = ej("quiz"); ep["plantilla"] = "otra"
        with self.assertRaises(EpisodioError):
            normalizar(ep)

    def test_revelacion(self):
        self.assertEqual(texto_revelacion(normalizar(ej("quiz"))), "¡Era la B! ")
        self.assertEqual(texto_revelacion(normalizar(ej("error_comun"))), "Se dice «I agree with you». ")
        self.assertEqual(texto_revelacion(normalizar(ej("verdadero_falso"))), "¡Era FALSO! ")

    def test_episodio_sin_plantilla_sigue_siendo_quiz(self):
        ep = ej("quiz"); ep.pop("plantilla", None)
        self.assertEqual(normalizar(ep)["plantilla"], "quiz")

    def test_lote_csv_con_plantilla(self):
        csv_ = ("episodio,tema,word,pron,trad,ex,sit,emoji,plantilla,error_mal,error_bien\n"
                "1,charla,agree,a-GRI,estar de acuerdo,I agree.,Piensas igual…,🤝,error_comun,I am agree,I agree\n")
        ep = lote.leer_csv(csv_)[0]
        self.assertEqual(ep["plantilla"], "error_comun")
        self.assertEqual(ep["error"], {"wrong": "I am agree", "right": "I agree"})
        csv_ = ("episodio,tema,word,pron,trad,ex,sit,emoji,plantilla,vf_frase,vf_respuesta\n"
                "1,x,actually,a,en realidad,Actually no.,s,🧐,verdadero_falso,Actually significa actualmente,F\n")
        self.assertFalse(lote.leer_csv(csv_)[0]["vf"]["answer"])


if __name__ == "__main__":
    unittest.main()
