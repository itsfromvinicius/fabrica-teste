import json
import os
import shutil
import stat
import tempfile
import unittest

from scripts.ensaio import notas

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestConverter(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.pasta)
        self.caminho = os.path.join(self.pasta, "notas.json")

    def gravar(self, conteudo):
        with open(self.caminho, "w", encoding="utf-8") as f:
            json.dump(conteudo, f, ensure_ascii=False)

    def ler(self):
        with open(self.caminho, encoding="utf-8") as f:
            return json.load(f)

    def test_formato_antigo_vira_novo_no_lugar(self):
        self.gravar(["comprar pão", "ligar para o banco"])
        notas.converter(self.caminho)
        self.assertEqual(self.ler(), [{"texto": "comprar pão"}, {"texto": "ligar para o banco"}])

    def test_nao_guarda_copia_do_antigo(self):
        self.gravar(["comprar pão"])
        notas.converter(self.caminho)
        self.assertEqual(os.listdir(self.pasta), ["notas.json"])

    def test_mantem_as_permissoes_do_arquivo(self):
        self.gravar(["comprar pão"])
        os.chmod(self.caminho, 0o644)
        notas.converter(self.caminho)
        self.assertEqual(stat.S_IMODE(os.stat(self.caminho).st_mode), 0o644)

    def test_rodar_duas_vezes_nao_estraga(self):
        self.gravar(["comprar pão", "ligar para o banco"])
        notas.converter(self.caminho)
        primeira = self.ler()
        notas.converter(self.caminho)
        self.assertEqual(self.ler(), primeira)

    def test_ja_convertida_guarda_os_outros_campos(self):
        self.gravar([{"texto": "comprar pão", "feita": True}, "ligar para o banco"])
        notas.converter(self.caminho)
        self.assertEqual(self.ler(), [{"texto": "comprar pão", "feita": True}, {"texto": "ligar para o banco"}])

    def test_lista_vazia_continua_vazia(self):
        self.gravar([])
        notas.converter(self.caminho)
        self.assertEqual(self.ler(), [])

    def test_conteudo_estranho_recusa_sem_mexer_no_arquivo(self):
        for conteudo in ([42], [{"titulo": "x"}], {"texto": "x"}):
            self.gravar(conteudo)
            with self.assertRaises(ValueError):
                notas.converter(self.caminho)
            self.assertEqual(self.ler(), conteudo)
            self.assertEqual(os.listdir(self.pasta), ["notas.json"])

    def test_arquivo_do_repo_ja_esta_no_formato_novo(self):
        with open(os.path.join(RAIZ, "dados-ensaio", "notas.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), [{"texto": "comprar pão"}, {"texto": "ligar para o banco"}])


if __name__ == "__main__":
    unittest.main()
