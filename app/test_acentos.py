import unittest

from acentos import sem_acentos


class SemAcentos(unittest.TestCase):
    def test_mantem_maiusculas(self):
        self.assertEqual(sem_acentos("Ação ÉPICA"), "Acao EPICA")

    def test_resto_igual(self):
        self.assertEqual(sem_acentos("a-b, 1 ≠ 2!"), "a-b, 1 ≠ 2!")

    def test_texto_decomposto(self):
        self.assertEqual(sem_acentos("Ac\u0327a\u0303o"), "Acao")
