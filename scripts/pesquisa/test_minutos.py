import unittest

from scripts.pesquisa import minutos


class EmMinutos(unittest.TestCase):
    def test_escreve_minutos_e_segundos(self):
        for segundos, texto in {0: "0:00", 9: "0:09", 60: "1:00", 754: "12:34"}.items():
            with self.subTest(segundos):
                self.assertEqual(minutos.em_minutos(segundos), texto)

    def test_duracao_negativa_e_erro(self):
        with self.assertRaises(ValueError):
            minutos.em_minutos(-1)
