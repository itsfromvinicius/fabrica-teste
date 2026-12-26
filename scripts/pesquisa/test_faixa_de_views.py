import unittest

from scripts.pesquisa.faixa_de_views import faixa_de_views


class TestFaixaDeViews(unittest.TestCase):
    def test_limites_exatos_de_cada_faixa(self):
        casos = [(0, "pequeno"), (999, "pequeno"), (1_000, "medio"), (99_999, "medio"), (100_000, "grande")]
        for views, faixa in casos:
            with self.subTest(views=views):
                self.assertEqual(faixa_de_views(views), faixa)

    def test_sem_views_da_sem_dado(self):
        self.assertEqual(faixa_de_views(None), "sem dado")

    def test_views_negativas_levantam_erro(self):
        with self.assertRaises(ValueError):
            faixa_de_views(-1)


if __name__ == "__main__":
    unittest.main()
