import unittest

from scripts.ensaio import relogio


class SegundosDoRelogio(unittest.TestCase):
    def test_minutos_e_segundos(self):
        self.assertEqual(relogio.segundos_do_relogio("1:15"), 75)
        self.assertEqual(relogio.segundos_do_relogio("0:09"), 9)

    def test_horas_minutos_e_segundos(self):
        self.assertEqual(relogio.segundos_do_relogio("1:01:01"), 3661)

    def test_primeiro_campo_sem_teto(self):
        self.assertEqual(relogio.segundos_do_relogio("75:00"), 4500)

    def test_campo_depois_do_primeiro_com_60_ou_mais(self):
        for texto in ("1:75", "1:60", "1:60:00", "1:00:60"):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                relogio.segundos_do_relogio(texto)

    def test_texto_vazio(self):
        with self.assertRaises(ValueError):
            relogio.segundos_do_relogio("")

    def test_com_letra(self):
        for texto in ("abc", "1:1a", "a1:15"):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                relogio.segundos_do_relogio(texto)

    def test_com_sinal(self):
        for texto in ("-1:15", "+1:15", "1:-15"):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                relogio.segundos_do_relogio(texto)

    def test_numero_so(self):
        with self.assertRaises(ValueError):
            relogio.segundos_do_relogio("15")

    def test_formas_que_int_aceitaria(self):
        for texto in ("１:15", " 1:15", "1:15\n", "1_0:15", "1:5", "1:01:01:01"):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                relogio.segundos_do_relogio(texto)

    def test_nao_texto(self):
        for valor in (None, 75, b"1:15"):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                relogio.segundos_do_relogio(valor)


if __name__ == "__main__":
    unittest.main()
