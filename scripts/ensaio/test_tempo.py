import unittest

from scripts.ensaio.tempo import tempo_legivel


class TestTempoLegivel(unittest.TestCase):
    def test_so_segundos(self):
        self.assertEqual(tempo_legivel(0), "0 s")
        self.assertEqual(tempo_legivel(59), "59 s")

    def test_minutos(self):
        self.assertEqual(tempo_legivel(60), "1 min")
        self.assertEqual(tempo_legivel(75), "1 min 15 s")

    def test_horas(self):
        self.assertEqual(tempo_legivel(3600), "1 h")
        self.assertEqual(tempo_legivel(3661), "1 h 1 min 1 s")

    def test_horas_e_segundos_sem_minutos(self):
        self.assertEqual(tempo_legivel(3605), "1 h 5 s")

    def test_fracao_arredonda_para_baixo(self):
        self.assertEqual(tempo_legivel(59.9), "59 s")
        self.assertEqual(tempo_legivel(0.5), "0 s")

    def test_negativo_levanta(self):
        with self.assertRaises(ValueError):
            tempo_legivel(-1)
        with self.assertRaises(ValueError):
            tempo_legivel(-0.1)


if __name__ == "__main__":
    unittest.main()
