import unittest
from unittest import mock

from scripts import crew
from scripts.freios import github_api

SHA = "c48322ea675c5b02f3ab1cc59467dc8a67de1c9b"
SLUG = "dono/home-repo"
CORPO = "**Door:** two-way: reverter o commit.\n\n- **Atenção:** MÉDIA\n- **Categoria:** recurso\n\nSem issue\n"
REGISTRO = "Veredito: CLEAN\nHead: %s\nAutor: home-a\nRevisor: home-b\nRisco: BAIXA\nPorta: two-way\n" % SHA


def pr(porta=None, **troca):
    base = dict(corpo=CORPO, registros=[REGISTRO], head=SHA, arquivos=["scripts/posts_x/app.py"], autor="dono", criada="2026-12-26T10:00:00Z", base="main")
    if porta is not None:
        base["corpo"] = CORPO.replace("**Door:** two-way: reverter o commit.", porta)
    return dict(base, **troca)


class Porta(unittest.TestCase):
    def setUp(self):
        self.porta = crew.module("crew_porta")

    def test_ida_e_volta_confirmada_pelo_revisor_passa(self):
        for linha in ("**Door:** two-way: git revert", "- **Door:** Two-way", "Door: ida e volta: `git revert`"):
            with self.subTest(linha):
                self.assertEqual(self.porta.motivos(SLUG, SHA, pr(linha)), [])

    def test_cada_falta_sozinha_segura_a_pr(self):
        outro = REGISTRO.replace("Porta: two-way", "Porta: one-way")
        casos = {
            "one-way": (pr("**Door:** one-way"), "sem ressalva"),
            "ressalva": (pr("**Door:** two-way, menos os dados já apagados"), "sem ressalva"),
            "as duas palavras": (pr("**Door:** two-way: o código; one-way: o envio"), "sem ressalva"),
            "nega": (pr("**Door:** não é two-way"), "sem ressalva"),
            "sem Door": (pr(""), "sem ressalva"),
            "duas portas": (pr("**Door:** two-way\n**Door:** two-way"), "única linha"),
            "Door só em citação": (pr("> **Door:** two-way"), "sem ressalva"),
            "revisor calado": (pr(registros=[REGISTRO.replace("Porta: two-way\n", "")]), "revisor não confirmou"),
            "revisor discorda": (pr(registros=[outro]), "revisor não confirmou"),
            "um revisor discorda": (pr(registros=[REGISTRO, outro]), "revisor não confirmou"),
            "código que publica": (pr(arquivos=["a.py", "scripts/video/publicar/envio.py"]), "código que publica: scripts/video/publicar/envio.py"),
            "sem arquivos": (pr(arquivos=[]), "ler os arquivos"),
            "outra base": (pr(base="pi/outra"), "direto na main"),
            "registro reprovado": (pr(corpo=CORPO.replace("Sem issue", "")), "não vale para o head"),
        }
        for nome, (dados, motivo) in casos.items():
            with self.subTest(nome):
                achados = self.porta.motivos(SLUG, SHA, dados)
                self.assertEqual(len(achados), 1, achados)
                self.assertIn(motivo, achados[0])

    def test_trava_segredo_licenca_e_codigo_que_publica_sobem(self):
        for caminho in ("scripts/freios/x.py", "scripts/fabrica/porta.py", ".github/workflows/x.yml", "scripts/crew_porta.py", ".pi/extensions/crew-trava.ts", "repos.json",
                        "AGENTS.md", "scripts/coletor/segredo.py", "config/logins.json", "scripts/video/publicar/envio.py", "LICENSE"):
            with self.subTest(caminho):
                achados = self.porta.travas(["a.py", caminho])
                self.assertEqual(achados, [caminho])
        self.assertEqual(self.porta.travas(["docs/video/publicar.md", "scripts/coletor/temas.py"]), [])

    def test_commit_diferente_do_conferido_nao_passa(self):
        self.assertIn("não é o commit", self.porta.motivos(SLUG, "a" * 40, pr())[0])

    def test_repo_que_publica_da_main_nunca_passa(self):
        for slug in ("dono/PerpetualMiner", "dono/perpetualminer-site", "dono/outro"):
            with self.subTest(slug):
                self.assertIn("publica a partir da main", self.porta.motivos(slug, SHA, pr())[0])

    def test_a_recusa_diz_o_que_faltou_e_como_subir(self):
        ficha = dict(pr=SLUG + "#7", slug=SLUG, numero=7, head=SHA)
        with mock.patch.object(github_api, "ler_pr", return_value=pr()):
            self.porta.conferir(ficha)
        with mock.patch.object(github_api, "ler_pr", return_value=pr("**Door:** one-way")), self.assertRaises(crew.Fail) as e:
            self.porta.conferir(ficha)
        self.assertIn("two-way", e.exception.error)
        self.assertIn("SEM VOLTA dono/home-repo#7", e.exception.error)
        with mock.patch.object(github_api, "ler_pr", side_effect=github_api.ErroDoGitHub("503")), self.assertRaisesRegex(crew.Fail, "não li a PR"):
            self.porta.conferir(ficha)

    def test_arquivo_renomeado_para_fora_da_trava_conta_pelo_nome_antigo(self):
        caminhos = github_api.caminhos_dos_arquivos([dict(filename="scripts/x.py", previous_filename="scripts/freios/x.py")])
        self.assertEqual(self.porta.travas(caminhos), ["scripts/freios/x.py"])
