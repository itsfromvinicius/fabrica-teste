import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.fabrica import porta

REPO = "itsfromvinicius/home-repo"
CORPO = "## Merge Danger\n\n**Door:** Two-way.\n\nReverter o commit desfaz.\n\n**Atenção:** BAIXA\n"
CONFIRMA = {"qual": "ida_e_volta", "motivo": "reverter basta", "muda_dado_gravado": False, "efeito_para_fora": False, "publica_ou_apaga_na_conta": False,
            "mexe_em_segredo_ou_login": False, "afrouxa_trava_ou_freio": False, "revert_basta": True}


def bruto(*mudancas, modo="100644"):
    return "".join(f":100644 {modo} {'a' * 40} {'b' * 40} {estado}\0{caminho}\0" for estado, caminho in mudancas)


BOA = bruto(("M", "scripts/video/cor.py"))


class Porta(unittest.TestCase):
    def decidir(self, mudou=BOA, corpo=CORPO, revisor=CONFIRMA, repo=REPO):
        return porta.decidir(porta.Pedido(repo, mudou, corpo, revisor))

    def presa(self, **args):
        saida, motivos = self.decidir(**args)
        self.assertEqual(saida, porta.SEM_VOLTA)
        return " | ".join(motivos)

    def test_autor_e_revisor_dizem_ida_e_volta(self):
        for caminho in ("scripts/video/cor.py", "scripts/crew_prs.py", "docs/adr/a.md", "package.json", "scripts/coletor/__main__.py", "scripts/video/tokenizar.py"):
            for estado in "AMD":
                self.assertEqual(self.decidir(bruto((estado, caminho))), (porta.IDA_E_VOLTA, []))

    def test_o_revisor_que_discorda_ou_nao_sabe_prende(self):
        for qual in ("sem_volta", "nao_sei"):
            self.assertIn("não confirma", self.presa(revisor={**CONFIRMA, "qual": qual}))

    def test_o_revisor_que_se_contradiz_prende(self):
        for campo in porta.SIM_OU_NAO:
            with self.subTest(campo=campo):
                self.assertIn("mas aponta", self.presa(revisor={**CONFIRMA, campo: not CONFIRMA[campo]}))

    def test_one_way_vai_ao_dono(self):
        for dita in ("one-way", "One-way: mexe em x", "sem volta"):
            self.assertIn("o autor diz", self.presa(corpo=f"**Door:** {dita}"))

    def test_sem_linha_limpa_pede_ao_autor_e_nao_ao_dono(self):
        for corpo in ("", "nada", "Door:", "Door: two-way, menos o envio", "Door: two-way: `x desligar` desfaz", "Door: duas vias", "Door: `git revert`",
                      "Door: two-way\nDoor: two-way", "Door: two-way\nDoor: one-way", "Door: twо-way", "    Door: two-way", "\tDoor: two-way", "> Door: two-way",
                      "```\nDoor: two-way\n```", "<!-- Door: two-way -->", "Door: two-way\nPorta: sem volta", "Door: two-way\n\nO envio é one-way.",
                      "Door: two-way\n\n| Door | one-way |", "Door: two-way\n\nIsso é irreversível."):
            with self.subTest(corpo=corpo):
                saida, motivos = self.decidir(corpo=corpo)
                self.assertEqual(saida, porta.SEM_LINHA)
                self.assertEqual(len(motivos), 1)

    def test_a_linha_da_skill_vale_com_a_explicacao_embaixo(self):
        for corpo in ("**Door:** two-way\n\nReverter basta.", "- **Door:** two-way", "Door: ida e volta", "Door: `two-way`"):
            self.assertEqual(self.decidir(corpo=corpo)[0], porta.IDA_E_VOLTA)

    def test_a_lista_curta_de_veto_vale_mesmo_com_two_way(self):
        casos = {"travas": (".github/workflows/x.yml", "scripts/fabrica/porta.py", "scripts/freios/test_x.py", ".githooks/pre-push", ".pi/x.ts", ".claude/settings.json",
                            ".agents/skills/x/SKILL.md", "AGENTS.md", "docs/adr/CLAUDE.md", "scripts/crew_mesclar.py", "scripts/crew_triagem_pedido.py", "scripts/pessoal_trava.py",
                            ".gitattributes", "repos.json", ".GitHub/workflows/x.yml"),
                 "segredo e login": ("scripts/logins.py", "scripts/test_logins_freio.py", "config/logins.json", "scripts/coletor/segredo.py", "scripts/coletor/x_conta.py", ".env", ".env.local", "x/acesso.py"),
                 "publica ou apaga": ("scripts/video/publicar/envio.py", "scripts/posts_x/telas/a.js", "scripts/hostinger/dns.py"),
                 "licença": ("LICENSE", "docs/COPYING", "x/LICENSE-kenney.txt", "licença.md")}
        for nome, caminho, estado in ((n, c, e) for n, caminhos in casos.items() for c in caminhos for e in "AMD"):
            with self.subTest(caminho=caminho, estado=estado):
                self.assertIn(nome, self.presa(mudou=bruto(("M", "docs/a.md"), (estado, caminho))))

    def test_repositorio_que_publica_da_main_ou_desconhecido(self):
        self.assertIn("publicam a partir da main", self.presa(repo="itsfromvinicius/PerpetualMiner"))

    def test_ligacao_e_submodulo(self):
        for modo in ("120000", "160000"):
            self.assertIn("link simbólico", self.presa(mudou=bruto(("A", "docs/a"), modo=modo)))

    def test_lista_vazia_ou_cortada_nao_passa(self):
        cabecalho = f":100644 100644 {'a' * 40} {'b' * 40} M"
        for ruim in ("", BOA + cabecalho, BOA + cabecalho + "\0", BOA[:-1], BOA + "\0", BOA + cabecalho + "\0\0", BOA + ":100644\0docs/x.md\0"):
            with self.subTest(fim=ruim[-20:]):
                self.assertIn("cortada", self.presa(mudou=ruim))

    def test_resposta_fora_do_formato_prende(self):
        trocas = [{campo: ruim} for campo in porta.SIM_OU_NAO for ruim in ("false", "nao", "", None, 0, 1)]
        trocas += [{"qual": "sim"}, {"qual": None}, {"qual": []}, {"motivo": " "}, {"motivo": None}, {"a_mais": False}]
        faltando = [{k: v for k, v in CONFIRMA.items() if k != campo} for campo in CONFIRMA]
        for ruim in [{**CONFIRMA, **troca} for troca in trocas] + faltando + [None, "ida_e_volta", [], {}]:
            with self.subTest(resposta=ruim):
                self.assertIn("fora do formato", self.presa(revisor=ruim))

    def test_a_fabrica_nova_e_as_travas_de_nome_comum(self):
        for caminho in (".sandcastle/agent-workflows/review/prompt.md", ".husky/pre-commit", ".mcp.json", "scripts/x/.mcp.json",
                        "CODING_STANDARDS.md", ".github/PULL_REQUEST_TEMPLATE.md", ".github/dependabot.yml", ".agents/x.json"):
            with self.subTest(caminho=caminho):
                self.assertIn("a Fábrica", self.presa(mudou=bruto(("M", caminho))))

    def test_o_revisor_nao_ve_a_porta_do_autor(self):
        visto = porta.sem_a_porta("Muda a cor.\n**Door:** two-way\nA porta é de ida e volta\nImporta o módulo.\nÉ ONE WAY")
        self.assertEqual(visto, "Muda a cor.\nImporta o módulo.")

    def test_lista_longa_mostra_so_o_comeco(self):
        self.assertIn("e mais 2", self.presa(mudou=bruto(*(("A", f"scripts/fabrica/x{n}") for n in range(7)))))


class ComGitDeVerdade(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        self.git("init", "-q")
        (self.pasta / "docs/adr").mkdir(parents=True)
        (self.pasta / "docs/adr/a.md").write_text("x\n", encoding="utf-8")
        self.commit()

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=self.pasta, capture_output=True, text=True, check=True).stdout

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")

    def decisao(self):
        self.commit()
        return porta.decidir(porta.Pedido(REPO, self.git("diff", "--raw", "-z", "--no-renames", "--no-abbrev", "HEAD~1", "HEAD"), CORPO, CONFIRMA))[0]

    def test_texto_com_acento_no_nome(self):
        (self.pasta / "docs/adr/decisão nova.md").write_text("y\n", encoding="utf-8")
        self.assertEqual(self.decisao(), porta.IDA_E_VOLTA)

    def test_mover_da_fabrica_para_fora_e_visto_como_apagar(self):
        (self.pasta / "scripts/fabrica").mkdir(parents=True)
        (self.pasta / "scripts/fabrica/x.py").write_text("x = 1\n", encoding="utf-8")
        self.commit()
        (self.pasta / "scripts/fabrica/x.py").rename(self.pasta / "x.py")
        self.assertEqual(self.decisao(), porta.SEM_VOLTA)

    def test_link_simbolico(self):
        (self.pasta / "docs/adr/b.md").symlink_to("/etc/passwd")
        self.assertEqual(self.decisao(), porta.SEM_VOLTA)


if __name__ == "__main__":
    unittest.main()
