import unittest

from scripts.pesquisa.faixa_de_views import faixa_de_views


class TestFaixaDeViews(unittest.TestCase):
    def test_limites_das_faixas(self):
        casos = [
            (0, "pequeno"),
            (999, "pequeno"),
            (1_000, "medio"),
            (99_999, "medio"),
            (100_000, "grande"),
            (100_001, "grande"),
        ]
        for views, esperado in casos:
            with self.subTest(views=views):
                self.assertEqual(faixa_de_views(views), esperado)

    def test_sem_views_e_sem_dado(self):
        self.assertEqual(faixa_de_views(None), "sem dado")

    def test_negativo_e_erro(self):
        with self.assertRaises(ValueError):
            faixa_de_views(-1)


if __name__ == "__main__":
    unittest.main()
