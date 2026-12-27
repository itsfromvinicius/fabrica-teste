import unittest

from scripts.pesquisa.faixa_de_duracao import faixa_de_duracao


class TestFaixaDeDuracao(unittest.TestCase):
    def test_cada_duracao_cai_na_sua_faixa(self):
        casos = [
            (0, "curto"),
            (60, "curto"),
            (60.5, "medio"),
            (61, "medio"),
            (600, "medio"),
            (600.5, "longo"),
            (601, "longo"),
        ]
        for segundos, faixa in casos:
            with self.subTest(segundos=segundos):
                self.assertEqual(faixa_de_duracao(segundos), faixa)

    def test_sem_duracao_da_sem_dado(self):
        self.assertEqual(faixa_de_duracao(None), "sem dado")

    def test_duracao_negativa_levanta_erro(self):
        for segundos in (-1, -0.5):
            with self.subTest(segundos=segundos), self.assertRaisesRegex(ValueError, f"duração negativa: {segundos}"):
                faixa_de_duracao(segundos)


if __name__ == "__main__":
    unittest.main()
