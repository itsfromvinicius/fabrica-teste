import unittest

from scripts.ensaio.recados.disco_cheio import texto


class DiscoCheio(unittest.TestCase):
    def test_diz_quanto_sobra(self):
        self.assertEqual(texto(3), "O disco está cheio: sobram 3 GB.")


if __name__ == "__main__":
    unittest.main()
