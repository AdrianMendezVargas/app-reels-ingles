"""Pruebas de ia.py y lote.py con la IA simulada. Desde la carpeta app:  python -m unittest discover tests"""
import copy
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)
sys.path.insert(0, os.path.join(APP, "tests"))

import ia  # noqa: E402
import lote  # noqa: E402
from plantillas import EJEMPLO_QUIZ  # noqa: E402
from test_renderer import cfg, ep12  # noqa: E402


def cfg_ia():
    c = cfg()
    return c


class TestPublicacion(unittest.TestCase):
    def test_limpiar(self):
        ep = ia.limpiar_publicacion({"descripcion": "Aprende #rent hoy  ", "hashtags": ["aprendeingles", "#Ingles", "# ingles", "#inglés fácil", ""]}, cfg_ia())
        self.assertEqual(ep["descripcion"], "Aprende hoy")
        self.assertEqual(ep["hashtags"], ["#aprendeingles", "#Ingles", "#inglésfácil"])
        self.assertNotIn("hashtags", ia.limpiar_publicacion({"hashtags": []}, cfg_ia()))
        self.assertEqual(ia.limpiar_publicacion({"hashtags": "#a #b"}, cfg_ia())["hashtags"], ["#a", "#b"])

    def test_prompt_pide_publicacion(self):
        p = ia.construir_prompt("casa", cfg_ia())
        self.assertIn('"descripcion"', p)
        self.assertIn('"hashtags"', p)

    def test_proponer_publicacion(self):
        r = '{"descripcion": "Texto #x", "hashtags": ["a", "b"]}'
        d, t = ia.proponer_publicacion(ep12(), cfg_ia(), ejecutor=lambda p: r)
        self.assertEqual((d, t), ("Texto", ["#a", "#b"]))
        with self.assertRaises(ia.IAError):
            ia.proponer_publicacion(ep12(), cfg_ia(), ejecutor=lambda p: "{}")

    def test_proponer_limpia_publicacion(self):
        c = cfg_ia()
        ep = {**EJEMPLO_QUIZ, "number": "40", "descripcion": "Hola #x", "hashtags": ["uno", "#dos"]}
        with mock.patch("ia.validar", return_value=[]):
            r, probs = ia.proponer("casa", c, ejecutor=lambda p: json.dumps(ep))
        self.assertEqual((r["descripcion"], r["hashtags"]), ("Hola", ["#uno", "#dos"]))


class TestIA(unittest.TestCase):
    def test_extraer_json_con_ruido(self):
        t = 'Claro:\n```json\n{"a": 1}\n```\nlisto'
        self.assertEqual(ia.extraer_json(t), {"a": 1})
        with self.assertRaises(ia.IAError):
            ia.extraer_json("sin json")

    def test_comando_modelo_y_esfuerzo(self):
        c = cfg_ia()
        with mock.patch("ia.shutil.which", return_value="/bin/claude"):
            cmd = ia.comando(c, "opus", "high")
        self.assertEqual(cmd, ["/bin/claude", "-p", "--model", "opus", "--effort", "high"])
        with mock.patch("ia.shutil.which", return_value=None):
            with self.assertRaises(ia.IAError):
                ia.comando(c)

    def test_api_key_se_quita(self):
        c = cfg_ia()
        vistos = {}

        def fake_run(cmd, **kw):
            vistos.update(kw["env"])
            return mock.Mock(returncode=0, stdout="{}", stderr="")
        with mock.patch("ia.shutil.which", return_value="claude"), mock.patch("ia.sp.run", fake_run), \
                mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "x"}):
            ia.ejecutar("hola", c)
        self.assertNotIn("ANTHROPIC_API_KEY", vistos)

    def test_prompt_incluye_tema_y_esfuerzo_de_palabras(self):
        p = ia.construir_prompt("viajes", cfg_ia(), n_palabras=4, numero="20")
        self.assertIn("viajes", p)
        self.assertIn("Cantidad de palabras: 4", p)
        self.assertIn("gancho_tipo debe ser exactamente uno de: pregunta de desafío", p)

    def test_proponer_reintenta_con_el_error(self):
        malo = dict(EJEMPLO_QUIZ, words=EJEMPLO_QUIZ["words"][:1])
        bueno = ep12()
        prompts = []

        def ejecutor(p):
            prompts.append(p)
            return json.dumps(malo if len(prompts) == 1 else bueno, ensure_ascii=False)
        with mock.patch("ia.validar", side_effect=lambda ep, c: ["x"] if ep is not None and len(ep["words"]) < 3 else []):
            ep, probs = ia.proponer("casa", cfg_ia(), ejecutor=ejecutor)
        self.assertEqual(probs, [])
        self.assertEqual(len(prompts), 2)
        self.assertIn("no fue válida", prompts[1])


class TestVoz(unittest.TestCase):
    def test_pieza_vacia_del_gancho_es_error(self):
        from renderer import EpisodioError
        from renderer.escenas import normalizar
        ep = ep12()
        ep["hook_pieces"] = [["es", "¿Qué significa"], ["en", "  "]]
        with self.assertRaises(EpisodioError):
            normalizar(ep)


    def test_puntuacion_sola_se_une_a_la_frase_anterior(self):
        from renderer.escenas import normalizar
        ep = ep12()
        ep["hook_pieces"] = [["es", "Confiesa: ¿tienes un"], ["en", "crush"], ["es", "?"]]
        self.assertEqual(normalizar(ep)["hook_pieces"][-1], ("en", "crush?"))


class TestLote(unittest.TestCase):
    def test_csv_agrupa_por_episodio(self):
        eps = lote.leer_csv(lote.PLANTILLA_CSV)
        self.assertEqual(len(eps), 1)
        self.assertEqual(len(eps[0]["words"]), 3)
        self.assertEqual(eps[0]["quiz"]["answer"], 1)
        self.assertEqual(eps[0]["cta_mode"], "fill")

    def test_csv_sin_columnas(self):
        with self.assertRaises(ValueError):
            lote.leer_csv("a,b\n1,2\n")

    def test_json_lista_o_dict(self):
        self.assertEqual(lote.leer_json('[{"a":1}]'), [{"a": 1}])
        self.assertEqual(lote.leer_json('{"episodios":[{"a":1}]}'), [{"a": 1}])

    def test_revisar_numera_y_detecta_repetidas(self):
        eps = lote.leer_csv(lote.PLANTILLA_CSV)
        otro = copy.deepcopy(eps[0])
        with tempfile.TemporaryDirectory() as d:
            items = lote.revisar(eps + [otro], cfg_ia(), carpetas=(d,))
        self.assertEqual([i.ep["number"] for i in items], [items[0].ep["number"], str(int(items[0].ep["number"]) + 1).zfill(2)])
        self.assertTrue(any("repetida en el lote" in e for e in items[1].errores))

    def test_sin_quiz_ni_ia_es_error(self):
        eps = lote.leer_csv(lote.PLANTILLA_CSV)
        del eps[0]["quiz"]
        items = lote.revisar(eps, cfg_ia(), carpetas=())
        self.assertEqual(items[0].estado, "ERROR")


if __name__ == "__main__":
    unittest.main()
