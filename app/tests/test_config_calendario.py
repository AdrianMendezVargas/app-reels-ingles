"""Pruebas de config y calendario. Desde la carpeta app:  python -m unittest discover tests"""
import copy
import datetime as dt
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import DEFAULTS, ConfigError, load_config, save_config  # noqa: E402
from calendario import programar, resumen_por_dia  # noqa: E402

HOY = dt.date(2026, 12, 20)  # domingo


def eps(n):
    return [{"numero": str(i + 1).zfill(2)} for i in range(n)]


def cfg_con(**cal):
    c = copy.deepcopy(DEFAULTS)
    c["calendario"].update(cal)
    return c


class TestConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "config.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_sin_archivo_usa_defaults(self):
        self.assertEqual(load_config(self.path)["calendario"]["videos_por_dia"], 3)

    def test_guardar_y_leer(self):
        c = load_config(self.path)
        c["calendario"]["videos_por_dia"] = 5
        save_config(c, self.path)
        self.assertEqual(load_config(self.path)["calendario"]["videos_por_dia"], 5)

    def test_archivo_parcial_se_mezcla(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"calendario": {"videos_por_dia": 2}}, f)
        c = load_config(self.path)
        self.assertEqual(c["calendario"]["videos_por_dia"], 2)
        self.assertEqual(c["voz"]["velocidad"]["es"], "+10%")

    def test_valores_invalidos(self):
        for malo in (0, -1, "3", 2.5, True):
            with self.assertRaises(ConfigError):
                save_config(cfg_con(videos_por_dia=malo), self.path)
        with self.assertRaises(ConfigError):
            save_config(cfg_con(fecha_inicio="20/12/2026"), self.path)


class TestCalendario(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def por_dia(self, n_eps, **cal):
        plan = programar(eps(n_eps), cfg_con(**cal), root=self.root, hoy=HOY)
        return [len(v) for v in resumen_por_dia(plan).values()], plan

    def test_cambiar_videos_por_dia_cambia_el_reparto(self):
        self.assertEqual(self.por_dia(9, videos_por_dia=3)[0], [3, 3, 3])
        self.assertEqual(self.por_dia(9, videos_por_dia=2)[0], [2, 2, 2, 2, 1])
        self.assertEqual(self.por_dia(9, videos_por_dia=5)[0], [5, 4])
        self.assertEqual(self.por_dia(3, videos_por_dia=1)[0], [1, 1, 1])

    def test_empieza_manana_y_carpetas(self):
        _, plan = self.por_dia(4, videos_por_dia=3)
        self.assertEqual(plan[0]["fecha"], dt.date(2026, 12, 21))
        self.assertEqual(plan[3]["fecha"], dt.date(2026, 12, 22))
        self.assertEqual(plan[3]["orden_dia"], 1)
        self.assertEqual(plan[0]["carpeta"], os.path.join(self.root, "2026-12-21"))

    def test_fecha_inicio_y_dias_semana(self):
        # Solo lunes, miércoles y viernes desde el 2026-12-22 (martes).
        _, plan = self.por_dia(4, videos_por_dia=2, fecha_inicio="2026-12-22", dias_semana=[0, 2, 4])
        self.assertEqual([p["fecha"].isoformat() for p in plan],
                         ["2026-12-23", "2026-12-23", "2026-12-25", "2026-12-25"])

    def test_orden_por_numero(self):
        desorden = [{"numero": "03"}, {"numero": "01"}, {"numero": "02"}]
        plan = programar(desorden, cfg_con(videos_por_dia=3), root=self.root, hoy=HOY)
        self.assertEqual([p["episodio"]["numero"] for p in plan], ["01", "02", "03"])

    def test_continua_y_completa_ultimo_dia(self):
        d = os.path.join(self.root, "2026-12-22")
        os.makedirs(d)
        open(os.path.join(d, "reel_13.mp4"), "w").close()
        _, plan = self.por_dia(4, videos_por_dia=3)
        self.assertEqual([p["fecha"].isoformat() for p in plan],
                         ["2026-12-22", "2026-12-22", "2026-12-23", "2026-12-23"])
        self.assertEqual(plan[0]["orden_dia"], 2)

    def test_carpetas_pasadas_no_programan_en_el_pasado(self):
        os.makedirs(os.path.join(self.root, "2026-12-01"))
        _, plan = self.por_dia(1, videos_por_dia=3)
        self.assertEqual(plan[0]["fecha"], dt.date(2026, 12, 21))


if __name__ == "__main__":
    unittest.main()
