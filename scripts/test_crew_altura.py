import os
import unittest
from unittest import mock

from scripts import crew_altura


class Altura(unittest.TestCase):
    def test_o_valor_pedido_fica_entre_os_limites(self):
        casos = {"": 40, "alta": 40, "0": 40, "-5": 40, "1": 10, "10": 10, "55": 55, "100": 100, "900": 100}
        for valor, esperada in casos.items():
            with self.subTest(valor), mock.patch.dict(os.environ, {"CREW_ALTURA": valor}):
                self.assertEqual(crew_altura.altura(), esperada)

    def test_sem_a_variavel_vale_a_padrao(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("CREW_ALTURA", None)
            self.assertEqual(crew_altura.altura(), 40)
