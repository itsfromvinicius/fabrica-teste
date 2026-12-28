import unittest

from scripts.freios.registro_texto import igual


class TestPalavra(unittest.TestCase):
    def test_compara_sem_espacos_e_sem_caixa(self):
        self.assertTrue(igual("  TURQUESA ", "turquesa"))
