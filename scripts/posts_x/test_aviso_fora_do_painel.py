import os
import unittest
from unittest import mock

from scripts.posts_x import mao


class AvisoForaDoPainel(unittest.TestCase):
    def sessao(self, ambiente):
        with mock.patch.dict(os.environ, ambiente, clear=True), mock.patch.object(mao, "em_teste", return_value=False):
            with mock.patch.object(mao.subprocess, "run") as rodar:
                rodar.return_value.returncode = 0
                self.assertTrue(mao.avisar("oi"))
        return rodar.call_args.kwargs["env"]["CREW_HERDR_SESSION"]

    def test_o_relogio_avisa_mesmo_sem_estar_num_painel(self):
        self.assertEqual(self.sessao({"PATH": "/bin"}), "crew")

    def test_a_sessao_ja_escolhida_vale(self):
        self.assertEqual(self.sessao({"CREW_HERDR_SESSION": "outra"}), "outra")


if __name__ == "__main__":
    unittest.main()
