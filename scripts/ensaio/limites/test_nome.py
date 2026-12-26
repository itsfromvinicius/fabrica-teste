import unittest

from scripts.ensaio.limites.nome import MAIOR_NOME, cabe


class Nome(unittest.TestCase):
    def test_vale_ate_o_limite(self):
        self.assertTrue(cabe("a" * MAIOR_NOME))
        self.assertFalse(cabe("a" * (MAIOR_NOME + 1)))
        self.assertFalse(cabe(""))


if __name__ == "__main__":
    unittest.main()
