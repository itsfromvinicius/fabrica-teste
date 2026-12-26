import unittest

from scripts.ensaio.recados.aviso_de_backup import texto


class AvisoDeBackup(unittest.TestCase):
    def test_diz_que_nao_rodou_e_quanto_sobra(self):
        self.assertEqual(texto(3), "O backup não rodou. O disco está cheio: sobram 3 GB.")


if __name__ == "__main__":
    unittest.main()
