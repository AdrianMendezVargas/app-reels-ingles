import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ganchos
from plantillas import EJEMPLO_ERROR, EJEMPLO_QUIZ, EJEMPLO_VF


class TestGanchos(unittest.TestCase):
    def test_ejemplos_del_registro_pasan(self):
        for ep in (EJEMPLO_QUIZ, EJEMPLO_ERROR, EJEMPLO_VF):
            self.assertEqual(ganchos.revisar(ep)[0], [], ep["number"])

    def test_saludo_es_error_duro(self):
        ep = copy.deepcopy(EJEMPLO_ERROR)
        ep["hook_title"] = "Hola, hoy vamos a aprender"
        self.assertTrue(ganchos.revisar(ep)[0])

    def test_voz_larga_es_aviso(self):
        ep = copy.deepcopy(EJEMPLO_ERROR)
        ep["hook_pieces"] = [["es", "Seguro dices esto muy mal cada vez que hablas con amigos"], ["en", "I am agree"]]
        duros, suaves = ganchos.revisar(ep)
        self.assertEqual(duros, [])
        self.assertTrue(suaves)


if __name__ == "__main__":
    unittest.main()
