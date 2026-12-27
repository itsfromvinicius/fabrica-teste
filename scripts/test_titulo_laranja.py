import unittest

from scripts.freios.registro_texto import titulo_de


class TestTituloLaranja(unittest.TestCase):
    def test_laranja(self):
        self.assertEqual(titulo_de("## Laranja"), (2, "Laranja"))

    def test_texto_sem_titulo(self):
        self.assertIsNone(titulo_de("Laranja sem cerquilha"))

    def test_outro_nivel(self):
        self.assertEqual(titulo_de("# Laranja"), (1, "Laranja"))
