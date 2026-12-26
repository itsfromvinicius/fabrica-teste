import os
import subprocess
import types
import unittest
from unittest import mock

from scripts import crew, crew_pasta

SKILL = "---\nname: nova\ndescription: Faz algo.\n---\n\n# Nova\n"
WORKFLOW = "name: x\non: push\njobs:\n  a:\n    runs-on: ubuntu-24.04 # maquina\n    # so um passo\n    steps: []\n"


class Passar(unittest.TestCase):
    def setUp(self):
        crew_pasta.ambiente_isolado(self)
        self.passar = crew.module("crew_passar")
        self.base = crew_pasta.pasta_temporaria(self, "crew-passar-")
        self.raiz = os.path.dirname(os.path.dirname(os.path.abspath(crew.__file__)))

    def por(self, caminho, texto):
        alvo = os.path.join(self.base, caminho)
        os.makedirs(os.path.dirname(alvo), exist_ok=True)
        with open(alvo, "wb") as f:
            f.write(texto if isinstance(texto, bytes) else texto.encode())
        return alvo

    def preparar(self, origem, destino=None):
        return self.passar.preparar(os.path.join(self.base, origem), destino, self.raiz)

    def recusa(self, trecho, *args):
        with self.assertRaises(crew.Fail) as erro:
            self.preparar(*args)
        self.assertIn(trecho, erro.exception.error)

    def test_skill_vai_para_a_pasta_das_skills_com_o_link(self):
        self.por("nova/SKILL.md", SKILL)
        self.por("nova/scripts/a.sh", "#!/bin/sh\n# explica\necho oi # fim\n")
        destino, entrega = self.preparar("nova")
        self.assertEqual(destino, ".agents/skills/nova")
        self.assertEqual(entrega[".agents/skills/nova/scripts/a.sh"][1], b"#!/bin/sh\necho oi\n")
        arvore = os.path.join(self.base, "arvore")
        caminhos = self.passar.escrever(arvore, destino, entrega)
        self.assertIn(".claude/skills/nova", caminhos)
        self.assertEqual(os.readlink(os.path.join(arvore, ".claude/skills/nova")), "../../.agents/skills/nova")
        self.assertTrue(os.access(os.path.join(arvore, destino, "scripts/a.sh"), os.X_OK))

    def test_workflow_entra_desligado_e_sem_comentario(self):
        self.por("robo.yml", WORKFLOW)
        destino, entrega = self.preparar("robo.yml")
        self.assertEqual(destino, ".github/workflows-desligados/robo.yml")
        self.assertNotIn(b"#", entrega[destino][1])
        self.assertIn(b"    runs-on: ubuntu-24.04\n    steps: []\n", entrega[destino][1])
        self.assertIn("entra desligado", self.passar.corpo(destino, entrega))

    def test_documento_troca_so_o_fim_de_linha(self):
        self.por("guia.md", "# Guia\r\n\r\ntexto # nao e comentario\r\n")
        destino, entrega = self.preparar("guia.md")
        self.assertEqual((destino, entrega[destino][1]), ("docs/guia.md", b"# Guia\n\ntexto # nao e comentario\n"))

    def test_recusa_destino_fora_das_tres_pastas(self):
        self.por("guia.md", "# Guia\n")
        self.por("robo.yml", WORKFLOW)
        for destino in ("AGENTS.md", "docs/../AGENTS.md", "docs//x.md", "/docs/x.md", ".github/workflows/robo.yml", "scripts/x.py", ".pi/x.md"):
            self.recusa("recusado", "guia.md", destino)
        self.recusa("recusado", "robo.yml", ".github/workflows/robo.yml")
        self.recusa("não combina", "guia.md", ".agents/skills/guia")

    def test_recusa_atalho_binario_python_comentado_e_tipo_desconhecido(self):
        self.por("nova/SKILL.md", SKILL)
        os.symlink("/etc/hostname", os.path.join(self.base, "nova/segredo"))
        self.recusa("atalho não entra", "nova")
        self.por("bin/SKILL.md", SKILL)
        self.por("bin/a.dat", b"\xff\xfe\x00")
        self.recusa("binário", "bin")
        self.por("cobra/SKILL.md", SKILL)
        self.por("cobra/a.py", "x = 1  # um\n")
        self.recusa("Python", "cobra")
        self.por("solto.txt", "oi\n")
        self.recusa("não sei onde", "solto.txt")

    def test_arquivo_igual_sai_e_diferente_para(self):
        self.por("guia.md", "# Guia\n")
        destino, entrega = self.preparar("guia.md")
        self.por("arvore/docs/guia.md", "# Guia\n")
        arvore = os.path.join(self.base, "arvore")
        self.assertEqual(self.passar.so_o_que_falta(entrega, arvore), {})
        self.por("arvore/docs/guia.md", "# Outro\n")
        with self.assertRaises(crew.Fail) as erro:
            self.passar.so_o_que_falta(entrega, arvore)
        self.assertIn("O dono decide", erro.exception.error)
        self.assertEqual(destino, "docs/guia.md")

    def test_o_corpo_diz_que_a_origem_nao_esta_provada(self):
        self.por("guia.md", "# Guia\n")
        destino, entrega = self.preparar("guia.md")
        corpo = self.passar.corpo(destino, entrega)
        self.assertIn("ela não está provada", corpo)
        self.assertIn(self.passar.soma(b"# Guia\n"), corpo)

    def test_abre_a_pr_de_um_comando_so_e_nao_repete(self):
        origem = self.por("guia.md", "# Guia\n")
        git = {"GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@example.com", "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@example.com"}
        clone, remoto = os.path.join(self.base, "clone"), os.path.join(self.base, "remoto.git")
        os.makedirs(os.path.join(clone, "scripts"))
        with mock.patch.dict(os.environ, git):
            for comando in (["init", "-q", "--bare", "-b", "main", remoto], ["init", "-q", "-b", "main", clone],
                            ["-C", clone, "commit", "-q", "--allow-empty", "-m", "x"],
                            ["-C", clone, "remote", "add", "origin", remoto], ["-C", clone, "push", "-q", "origin", "main"]):
                subprocess.run(["git", *comando], check=True, capture_output=True)
            verdadeiro, pedidos = self.passar.rodar, []

            def rodar(argv, cwd, entrada=None):
                if argv[0] == "gh":
                    pedidos.append((argv, entrada))
                    return "https://github.com/dono/repo/pull/1"
                return verdadeiro(argv, cwd, entrada)

            pedido = types.SimpleNamespace(origem=origem, destino=None, dry_run=False)
            with mock.patch.object(self.passar, "rodar", rodar), \
                    mock.patch.object(self.passar, "__file__", os.path.join(clone, "scripts", "crew_passar.py")), \
                    mock.patch.object(self.passar, "limpar", lambda _caminho, conteudo, _raiz: conteudo):
                feito = self.passar.passar(pedido)
                with self.assertRaises(crew.Fail) as erro:
                    self.passar.passar(pedido)
        self.assertEqual((feito["pr"], len(pedidos)), ("https://github.com/dono/repo/pull/1", 1))
        self.assertIn("já foi passada", erro.exception.error)
        arvores = subprocess.run(["git", "-C", clone, "worktree", "list"], capture_output=True, text=True, check=True).stdout
        self.assertEqual(len(arvores.splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
