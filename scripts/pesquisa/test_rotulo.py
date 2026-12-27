import unittest

from scripts.pesquisa import rotulo
from scripts.pesquisa.folha import formatar_views


class Rotulo(unittest.TestCase):
    def test_junta_o_titulo_sem_sobra_e_as_views(self):
        self.assertEqual(rotulo.rotulo("  Um vídeo ", 1500), f"Um vídeo ({formatar_views(1500)})")
