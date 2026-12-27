import unittest

from scripts.video.observa.folga import horas_ate


class Folga(unittest.TestCase):
    def test_conta_as_horas_ate_a_cota_voltar(self):
        self.assertEqual(horas_ate("2026-12-27T12:30:00Z", "2026-12-27T10:00:00+00:00"), 2.5)

    def test_cota_que_ja_voltou_da_zero(self):
        self.assertEqual(horas_ate("2026-12-27T09:00:00Z", "2026-12-27T10:00:00Z"), 0)

    def test_hora_que_nao_da_para_ler(self):
        self.assertIsNone(horas_ate("amanhã", "2026-12-27T10:00:00Z"))


if __name__ == "__main__":
    unittest.main()
