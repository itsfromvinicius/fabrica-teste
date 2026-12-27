import unittest
from scripts.freios.registro_texto import igual


class TestPalavraAzul(unittest.TestCase):
    def test_igual_azul_com_acento_e_espacos(self):
        self.assertTrue(igual("  ÁZUL ", "azul"))


if __name__ == "__main__":
    unittest.main()
