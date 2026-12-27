import unittest
from scripts.freios.registro_texto import igual


class TestPalavraVerde(unittest.TestCase):
    def test_verde_minusculo(self):
        self.assertTrue(igual("verde", "verde"))

    def test_verde_maiusculo(self):
        self.assertTrue(igual("VERDE", "verde"))

    def test_azul_minusculo(self):
        self.assertTrue(igual("azul", "azul"))
