import unittest

from scripts.ensaio.cortes import duracao_media


class DuracaoMedia(unittest.TestCase):
    def test_a_media_e_exata(self):
        self.assertEqual(duracao_media([(0, 2), (2, 6)]), 3)
        self.assertEqual(duracao_media([(0, 1), (1, 3)]), 1.5)

    def test_lista_vazia_da_zero(self):
        self.assertEqual(duracao_media([]), 0)

    def test_corte_com_fim_antes_do_inicio_e_recusado_mesmo_com_media_positiva(self):
        with self.assertRaises(ValueError):
            duracao_media([(0, 4), (5, 3)])


if __name__ == "__main__":
    unittest.main()
