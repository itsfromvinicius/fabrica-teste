import unittest

from scripts.ensaio.tempo.relogio import em_relogio


class Relogio(unittest.TestCase):
    def test_minutos_e_segundos(self):
        casos = {0: "0:00", 9: "0:09", 60: "1:00", 125.9: "2:05", 3600: "60:00"}
        self.assertEqual(casos, {segundos: em_relogio(segundos) for segundos in casos})

    def test_negativo_e_recusado(self):
        with self.assertRaises(ValueError):
            em_relogio(-1)


if __name__ == "__main__":
    unittest.main()
