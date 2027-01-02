import unittest

from horas import soma_horas


class SomaHoras(unittest.TestCase):
    def test_soma_com_vai_um(self):
        self.assertEqual(soma_horas("01:45", "02:30"), "04:15")

    def test_passa_de_24_horas(self):
        self.assertEqual(soma_horas("23:30", "01:00"), "24:30")
