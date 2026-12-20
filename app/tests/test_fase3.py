"""Pruebas de la fase 3 (validación de config, calendario CSV/pendientes, pestañas de la app)."""
import copy
import csv
import datetime as dt
import io
import json
import os
import sys
import tempfile
import unittest

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)

import config as C  # noqa: E402
from calendario import a_csv, descripcion, episodios_pendientes, programar  # noqa: E402

FUENTE = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
EP13 = os.path.join(APP, "episodios", "ep13.json")


def cfg_con(seccion, **kv):
    c = copy.deepcopy(C.DEFAULTS)
    c[seccion].update(kv)
    return c


class TestValidacion(unittest.TestCase):
    def test_defaults_validos(self):
        C.validate(copy.deepcopy(C.DEFAULTS))

    def test_color_malo(self):
        for malo in ([1, 2], [256, 0, 0], ["a", 1, 2], "#fff", [1.5, 2, 3]):
            with self.assertRaises(C.ConfigError):
                C.validate(cfg_con("estilo", acento=malo))

    def test_zona_segura(self):
        with self.assertRaises(C.ConfigError):
            C.validate(cfg_con("estilo", zona_segura={"x_min": 500, "x_max": 400, "y_max": 1280}))

    def test_velocidad_y_motor(self):
        c = copy.deepcopy(C.DEFAULTS)
        c["voz"]["velocidad"]["es"] = "10"
        with self.assertRaises(C.ConfigError):
            C.validate(c)
        with self.assertRaises(C.ConfigError):
            C.validate(cfg_con("voz", motor="otro"))

    def test_duraciones_hashtags_encabezado(self):
        with self.assertRaises(C.ConfigError):
            C.validate(cfg_con("duraciones", palabra=-1))
        with self.assertRaises(C.ConfigError):
            C.validate(cfg_con("serie", hashtags=["sin_numeral"]))
        with self.assertRaises(C.ConfigError):
            C.validate(cfg_con("serie", encabezado="Serie {otra}"))

    def test_hex_rgb(self):
        self.assertEqual(C.rgb_a_hex([255, 107, 53]), "#ff6b35")
        self.assertEqual(C.hex_a_rgb("#ff6b35"), [255, 107, 53])


class TestCalendarioExtra(unittest.TestCase):
    def test_pendientes_ignora_los_ya_finales(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("13", "14"):
                with open(os.path.join(d, f"ep{n}.json"), "w", encoding="utf-8") as f:
                    json.dump({"number": n, "words": [{"word": "x"}]}, f)
            est = os.path.join(d, "estado.json")
            with open(est, "w", encoding="utf-8") as f:
                json.dump({"descartadas": [], "episodios": [{"numero": "13", "palabras": ["x"]}]}, f)
            self.assertEqual([e["number"] for e in episodios_pendientes(d, est)], ["14"])

    def test_csv(self):
        c = copy.deepcopy(C.DEFAULTS)
        with open(EP13, encoding="utf-8") as f:
            ep = json.load(f)
        plan = programar([ep], c, root="/nada", hoy=dt.date(2026, 12, 20))
        filas = list(csv.reader(io.StringIO(a_csv(plan, c))))
        self.assertEqual(filas[0][:3], ["fecha", "orden_dia", "episodio"])
        self.assertEqual(filas[1][0], "2026-12-21")
        self.assertIn("#aprendeingles", filas[1][5])
        self.assertIn(ep["words"][0]["word"], descripcion(ep, c))

    def test_csv_con_descripcion_y_hashtags_propios(self):
        c = copy.deepcopy(C.DEFAULTS)
        with open(EP13, encoding="utf-8") as f:
            ep = json.load(f)
        ep.update({"descripcion": "¿Sabes pedir algo al casero?", "hashtags": ["#casa", "#rent"]})
        plan = programar([ep], c, root="/nada", hoy=dt.date(2026, 12, 20))
        filas = list(csv.reader(io.StringIO(a_csv(plan, c))))
        self.assertEqual(filas[0][-1], "hashtags")
        self.assertEqual(filas[1][5], "¿Sabes pedir algo al casero?\n#casa #rent")
        self.assertEqual(filas[1][6], "#casa #rent")
        self.assertNotIn("#aprendeingles", filas[1][5])


@unittest.skipUnless(os.path.exists(FUENTE), "necesita una fuente de Linux para dibujar")
class TestPestañas(unittest.TestCase):
    def test_pestañas_sin_errores_y_guardar(self):
        from streamlit.testing.v1 import AppTest
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "config.json")
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump({"estilo": {"fuente": FUENTE, "fuente_emoji": FUENTE}}, f)
            C.CONFIG_PATH = ruta
            try:
                at = AppTest.from_file(os.path.join(APP, "app.py"), default_timeout=60).run()
                self.assertEqual(list(at.exception), [])
                at.number_input(key="cf_vpd").set_value(5).run()
                self.assertEqual(list(at.exception), [])
                at.button(key="cf_guardar").click().run()
                self.assertEqual(list(at.exception), [])
                with open(ruta, encoding="utf-8") as f:
                    self.assertEqual(json.load(f)["calendario"]["videos_por_dia"], 5)
            finally:
                C.CONFIG_PATH = os.path.join(APP, "config.json")


if __name__ == "__main__":
    unittest.main()
