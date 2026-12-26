import unittest

from scripts.ensaio.recados.disco_cheio import recado_de_disco


class DiscoCheio(unittest.TestCase):
    def test_diz_quanto_sobra(self):
        self.assertEqual(recado_de_disco(3), "O disco está cheio: sobram 3 GB.")

    def test_um_gb_fica_no_singular(self):
        self.assertEqual(recado_de_disco(1), "O disco está cheio: sobra 1 GB.")


if __name__ == "__main__":
    unittest.main()
