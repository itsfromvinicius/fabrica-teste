import unittest

from scripts.ensaio.cortes import duracao_media


class TestDuracaoMedia(unittest.TestCase):
    def test_media_exata(self):
        self.assertEqual(duracao_media([(0, 2), (2, 6)]), 3)

    def test_lista_vazia_da_zero(self):
        self.assertEqual(duracao_media([]), 0)

    def test_fim_antes_do_inicio_levanta_value_error(self):
        with self.assertRaises(ValueError):
            duracao_media([(0, 2), (5, 3)])


if __name__ == "__main__":
    unittest.main()
