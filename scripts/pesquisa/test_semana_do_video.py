import unittest

from scripts.pesquisa.semana_do_video import semana_do_video


class TestSemanaDoVideo(unittest.TestCase):
    def confere(self, casos):
        for publicado_em, segunda in casos:
            with self.subTest(publicado_em=publicado_em):
                self.assertEqual(semana_do_video(publicado_em), segunda)

    def test_devolve_a_segunda_feira_da_semana(self):
        self.confere(
            [
                ("2026-12-24T15:00:00+00:00", "2026-12-21"),
                ("2026-12-21T15:00:00+00:00", "2026-12-21"),
                ("2026-12-27T15:00:00+00:00", "2026-12-21"),
                ("2027-01-01T15:00:00+00:00", "2026-12-28"),
            ]
        )

    def test_a_semana_vira_a_meia_noite_de_fortaleza(self):
        self.confere(
            [
                ("2026-12-28T00:00:00+00:00", "2026-12-21"),
                ("2026-12-28T02:59:59+00:00", "2026-12-21"),
                ("2026-12-28T03:00:00+00:00", "2026-12-28"),
            ]
        )


if __name__ == "__main__":
    unittest.main()
