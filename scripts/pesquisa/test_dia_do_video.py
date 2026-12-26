import unittest

from scripts.pesquisa.dia_do_video import dia_do_video


class DiaDoVideo(unittest.TestCase):
    def test_diz_o_dia_da_publicacao(self):
        self.assertEqual(dia_do_video("2026-12-24T15:00:00+00:00"), "2026-12-24")

    def test_virada_de_ano(self):
        self.assertEqual(dia_do_video("2027-01-01T15:00:00+00:00"), "2027-01-01")

    def test_o_dia_vira_a_meia_noite_de_fortaleza(self):
        self.assertEqual(dia_do_video("2026-12-25T02:59:59+00:00"), "2026-12-24")
        self.assertEqual(dia_do_video("2026-12-25T03:00:00+00:00"), "2026-12-25")


if __name__ == "__main__":
    unittest.main()
