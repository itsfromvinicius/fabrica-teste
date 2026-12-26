import json
import unittest
from pathlib import Path
from unittest import mock

from scripts.mutar import __main__ as principal
from scripts.mutar import diff, remoto
from scripts.mutar.apoio_de_teste_mutar import Repo

RODADA = {"databaseId": 7, "status": "completed", "url": "u/7"}


class Envio(Repo):
    def setUp(self):
        super().setUp()
        self.origem = self.pasta / "origem.git"
        diff.git(self.pasta, "init", "-q", "--bare", str(self.origem))
        self.commitar(m="x = 1\n")
        self.escrever(remoto.MOLDE, "base: __BASE__\n")
        self.escrever(".gitignore", "ignorado.py\n")
        self.commitar()
        self.git("remote", "add", "origin", str(self.origem))
        for nome, valor in (("user.name", "t"), ("user.email", "t@localhost")):
            self.git("config", nome, valor)
        self.escrever("m.py", "x = 2\n")
        self.escrever("novo.py", "y = 1\n")
        self.escrever("ignorado.py", "z = 1\n")
        self.escrever("anotacao.txt", "privado")
        for alvo, falso in (("repositorio", lambda _: "dono/repo"), ("_conferir_o_envio", lambda *_: None)):
            remendo = mock.patch.object(remoto, alvo, falso)
            remendo.start()
            self.addCleanup(remendo.stop)

    def ramos(self):
        return diff.git(self.origem, "branch", "--format=%(refname:short)").split()

    def gh(self, rodada, vistos):
        def chamar(*args):
            vistos.append(args[:2])
            if args[1] == "list":
                ramo = [r for r in self.ramos() if r.startswith("medida/mutar-")][0]
                vistos.append(diff.git(self.origem, "ls-tree", "-r", "--name-only", ramo).split())
                vistos.append(diff.git(self.origem, "show", f"{ramo}:{remoto.WORKFLOW}"))
                return json.dumps([rodada])
            if args[1] == "download":
                Path(args[-1], "mutar.json").write_text('{"ok": 1}', encoding="utf-8")
            return ""

        return chamar

    def test_envia_o_estado_atual_traz_o_relatorio_e_apaga_o_ramo(self):
        antes, vistos = self.git("status", "--porcelain"), []
        avisos = []
        dados = remoto.rodar(self.raiz, "abc123", remoto.Ganchos(avisos.append, chamar=self.gh(RODADA, vistos)))
        self.assertEqual(dados, {"ok": 1})
        self.assertEqual(vistos[1], [".github/workflows/mutar-remoto.yml", ".gitignore", "m.py", "novo.py", remoto.MOLDE])
        self.assertEqual(vistos[2], "base: abc123\n")
        self.assertIn("anotacao.txt", " ".join(avisos))
        self.assertEqual(self.git("status", "--porcelain"), antes)
        self.assertEqual(self.ramos(), [])

    def test_ctrl_c_cancela_a_rodada_e_apaga_o_ramo(self):
        vistos, antes = [], self.git("status", "--porcelain")

        def interrompe(_):
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            remoto.rodar(self.raiz, "abc", remoto.Ganchos(str, interrompe, self.gh(RODADA | {"status": "in_progress"}, vistos)))
        self.assertIn(("run", "cancel"), vistos)
        self.assertEqual((self.ramos(), self.git("status", "--porcelain")), ([], antes))

    def test_rodada_sem_relatorio_reprova(self):
        def chamar(*args):
            if args[1] == "download":
                raise remoto.Falhou("sem artefato")
            return json.dumps([RODADA])

        with self.assertRaisesRegex(remoto.Falhou, "sem relatório: u/7"):
            remoto.rodar(self.raiz, "abc", remoto.Ganchos(str, chamar=chamar))
        self.assertEqual(self.ramos(), [])

    def test_espera_que_estoura(self):
        with mock.patch.object(remoto, "PRAZO_S", 0), self.assertRaisesRegex(remoto.Falhou, "não terminou"):
            remoto.esperar("d/r", "ramo", chamar=self.fail)


class Guardas(unittest.TestCase):
    def test_freio_recusa_e_nada_sai(self):
        recusa = mock.Mock(returncode=1, stdout="segredo em a.py", stderr="")
        with mock.patch.object(remoto.subprocess, "run", return_value=recusa) as rodar:
            with self.assertRaisesRegex(remoto.Falhou, "segredo em a.py"):
                remoto._conferir_o_envio(".", {})
        comando = rodar.call_args.args[0]
        self.assertEqual(comando[2:], ["--commit", "--so", "segredo", "--so", "dados_pessoais", "--so", "binario"])

    def test_dono_e_nome_do_origin(self):
        for url in ("https://github.com/d/r\n", "https://github.com/d/r.git", "git@github.com:d/r.git"):
            with mock.patch.object(remoto.diff, "git", return_value=url):
                self.assertEqual(remoto.repositorio("."), "d/r")
        with mock.patch.object(remoto.diff, "git", return_value="/tmp/x.git"):
            self.assertRaises(remoto.Falhou, remoto.repositorio, ".")

    def test_fora_do_actions_nao_muta(self):
        with self.assertRaisesRegex(remoto.Falhou, "não roda nesta máquina"):
            principal.executar(".", principal.argumentos(["--aqui"]), False)

    def test_sem_codigo_ou_com_problema_nao_vai_ao_actions(self):
        casos = (({"problemas": []}, {}), ({"problemas": ["p"]}, {"a.py": {1}}))
        for dados, codigo in casos:
            with mock.patch.object(principal.aqui, "planejar", return_value=(dados, codigo)):
                with mock.patch.object(principal.remoto, "rodar", self.fail):
                    self.assertEqual(principal.executar(".", principal.argumentos([]), False), dados)


if __name__ == "__main__":
    unittest.main()
