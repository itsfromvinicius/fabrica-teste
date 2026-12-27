import unittest
from scripts.freios.registro_texto import igual


class TestPalavraAzul(unittest.TestCase):
    def test_azul_com_espacos_e_acento(self):
        self.assertTrue(igual("  ÁZUL ", "azul"))
