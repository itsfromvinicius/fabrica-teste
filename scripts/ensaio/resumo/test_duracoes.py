import unittest

from scripts.ensaio.resumo import duracoes


class Duracoes(unittest.TestCase):
    def test_varios_cortes_na_mesma_ordem(self):
        self.assertEqual(
            duracoes.duracoes([(0, 5), (10, 12), (3, 30)]),
            [5, 2, 27],
        )

    def test_valores_float(self):
        resultado = duracoes.duracoes([(1.5, 4.0), (0, 2.25)])
        self.assertEqual(len(resultado), 2)
        self.assertAlmostEqual(resultado[0], 2.5)
        self.assertAlmostEqual(resultado[1], 2.25)

    def test_lista_vazia(self):
        self.assertEqual(duracoes.duracoes([]), [])

    def test_fim_igual_ao_inicio(self):
        self.assertEqual(duracoes.duracoes([(7, 7)]), [0])

    def test_fim_antes_do_inicio(self):
        casos = {
            "comeco": [(9, 3), (0, 1), (2, 4)],
            "meio": [(0, 1), (9, 3), (2, 4)],
            "fim": [(0, 1), (2, 4), (9, 3)],
        }
        for onde, cortes in casos.items():
            with self.subTest(onde=onde):
                with self.assertRaises(ValueError) as erro:
                    duracoes.duracoes(cortes)
                self.assertIn("(9, 3)", str(erro.exception))


if __name__ == "__main__":
    unittest.main()
