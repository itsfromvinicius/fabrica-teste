import os
import unittest
from unittest import mock

from scripts import crew_largura


class Largura(unittest.TestCase):
    def setUp(self):
        ambiente = mock.patch.dict(os.environ)
        ambiente.start()
        self.addCleanup(ambiente.stop)
        os.environ.pop("CREW_LARGURA", None)

    def conferir(self, casos):
        for valor, esperada in casos.items():
            with self.subTest(valor):
                os.environ["CREW_LARGURA"] = valor
                self.assertEqual(crew_largura.largura(), esperada)

    def test_sem_a_variavel_vale_100(self):
        self.assertEqual(crew_largura.largura(), 100)

    def test_valor_que_nao_e_inteiro_positivo_vale_100(self):
        self.conferir({"": 100, "larga": 100, "80.5": 100, "0": 100, "-50": 100})

    def test_menor_que_40_vale_40(self):
        self.conferir({"1": 40, "39": 40})

    def test_maior_que_200_vale_200(self):
        self.conferir({"201": 200, "5000": 200})

    def test_entre_os_limites_vale_o_proprio_numero(self):
        self.conferir({"40": 40, "41": 41, "120": 120, "199": 199, "200": 200})

    def test_le_a_variavel_a_cada_chamada(self):
        os.environ["CREW_LARGURA"] = "80"
        self.assertEqual(crew_largura.largura(), 80)
        os.environ["CREW_LARGURA"] = "150"
        self.assertEqual(crew_largura.largura(), 150)
        del os.environ["CREW_LARGURA"]
        self.assertEqual(crew_largura.largura(), 100)


if __name__ == "__main__":
    unittest.main()
