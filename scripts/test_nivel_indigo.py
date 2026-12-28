import unittest

from scripts.freios.registro_texto import titulo_de


class TestNivelIndigo(unittest.TestCase):
    def test_tres_cerquilhas(self):
        self.assertEqual(titulo_de("### Índigo"), (2, "Índigo"))
