import unittest

from scripts.freios.registro_texto import titulo_de


class TestTituloLaranja(unittest.TestCase):
    def test_laranja(self):
        self.assertEqual(titulo_de("## Laranja"), (2, "Laranja"))
