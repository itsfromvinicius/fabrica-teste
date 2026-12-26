import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.fabrica import porta

CORPO = "## Merge Danger\n\n**Door:** Two-way.\n\n**Atenção:** BAIXA\n"
LIVRES = ("docs/adr/0004-x.md", "docs/research/cota.md", "scripts/video/montar/test_corte.py", "scripts/coletor/test_x.py",
          "scripts/video/cor.py", "scripts/pesquisa/folha.py")


def bruto(*mudancas, modo="100644"):
    return "".join(f":100644 {modo} {'a' * 40} {'b' * 40} {estado}\0{caminho}\0" for estado, caminho in mudancas)


class Porta(unittest.TestCase):
    def decidir(self, mudou, corpo=CORPO, risco="BAIXA", vivos=()):
        return porta.decidir(porta.Pedido(mudou, corpo, risco), vivos)

    def presa(self, *args, **kwargs):
        saida, motivos = self.decidir(*args, **kwargs)
        self.assertEqual(saida, porta.SEM_VOLTA)
        self.assertTrue(motivos)
        return " | ".join(motivos)

    def test_o_que_esta_na_lista_entra_sozinho(self):
        for risco in ("BAIXA", "MÉDIA"):
            for estado in "AM":
                self.assertEqual(self.decidir(bruto(*((estado, c) for c in LIVRES)), risco=risco), (porta.IDA_E_VOLTA, []))

    def test_o_que_a_vps_ou_os_agentes_usam_nao_entra_sozinho(self):
        for caminho in ("scripts/posts_x/publicar.py", "scripts/coletor/x.py", "scripts/crew_prs.py", "scripts/test_crew.py",
                        "scripts/freios/test_freios.py", "scripts/fabrica/test_porta.py", "scripts/fabrica/porta.py", "AGENTS.md",
                        "docs/adr/CLAUDE.md", "docs/video/estilo.md", "docs/video/regras/a.json", "docs/pagina-de-voto.md", "docs/adr/x.py",
                        "docs/adr/sub/x.md", ".github/workflows/x.yml", ".agents/skills/x/SKILL.md", "repos.json", "package.json", "LICENSE",
                        "scripts/video/test_dados.json", "scripts/pesquisa/requirements.txt", "scripts/video/../posts_x/test_a.py",
                        "xdocs/adr/a.md", "docs/adr/a.md\n", "scripts/nova/test_a.py"):
            with self.subTest(caminho=caminho):
                self.assertIn("fora da lista", self.presa(bruto(("M", LIVRES[0]), ("M", caminho))))

    def test_apagar_trocar_tipo_e_link_simbolico_pedem_o_dono(self):
        for estado in "DTRCUX":
            self.presa(bruto((estado, LIVRES[0])))
        self.presa(bruto(("M", LIVRES[0]), modo="120000"))
        self.presa(bruto(("A", LIVRES[0]), modo="160000"))

    def test_o_revisor_sobe_o_risco_e_sem_risco_nao_passa(self):
        for risco in ("ALTA", "", None, "baixa", "NENHUM"):
            self.assertIn("risco", self.presa(bruto(("M", LIVRES[0])), risco=risco))

    def test_risco_baixo_nao_abre_caminho_preso(self):
        self.presa(bruto(("M", "scripts/crew.py")), risco="BAIXA")

    def test_a_porta_dita_no_corpo_tambem_segura(self):
        for corpo in ("", "Door: One-way", "Door: two-way\nDoor: one-way", "Door: two-way, mas publica um post", "> Door: two-way",
                      "<!-- Door: two-way -->", "Door:"):
            with self.subTest(corpo=corpo):
                self.assertIn("corpo", self.presa(bruto(("M", LIVRES[0])), corpo=corpo))
        self.assertEqual(self.decidir(bruto(("M", LIVRES[0])), corpo="Door: ida e volta")[0], porta.IDA_E_VOLTA)

    def test_o_que_um_servico_ligado_usa_pede_o_dono(self):
        vivos = {"scripts/video/cor.py"}
        self.assertIn("serviço ligado", self.presa(bruto(("M", "scripts/video/cor.py")), vivos=vivos))
        self.assertIn("serviço ligado", self.presa(bruto(("A", "scripts/video/cor/__init__.py")), vivos=vivos))
        self.assertEqual(self.decidir(bruto(("M", "scripts/video/luz.py")), vivos=vivos)[0], porta.IDA_E_VOLTA)

    def test_sem_mudanca_nao_passa(self):
        self.assertIn("não há mudança", self.presa(""))

    def test_lista_cortada_nao_passa(self):
        inteira = bruto(("M", LIVRES[0]), ("M", LIVRES[1]))
        self.assertEqual(self.decidir(inteira)[0], porta.IDA_E_VOLTA)
        cabecalho = f":100644 100644 {'a' * 40} {'b' * 40} M"
        for ruim in (inteira + cabecalho, inteira + cabecalho + "\0", inteira[:-1], inteira + "\0", inteira + cabecalho + "\0\0", inteira + ":100644\0docs/adr/x.md\0"):
            with self.subTest(fim=ruim[-20:]):
                self.assertIn("cortada", self.presa(ruim))

    def test_arquivo_novo_com_nome_de_biblioteca(self):
        for caminho in ("scripts/video/tela/json.py", "scripts/video/json/x.py"):
            self.assertIn("nome de biblioteca", self.presa(bruto(("A", caminho))))
        self.assertEqual(self.decidir(bruto(("M", "scripts/video/tela/json.py")))[0], porta.IDA_E_VOLTA)

    def test_lista_longa_mostra_so_o_comeco(self):
        self.assertIn("e mais 2", self.presa(bruto(*(("A", f"x{n}") for n in range(7)))))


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
        return porta.decidir(porta.Pedido(self.git("diff", "--raw", "-z", "--no-renames", "--no-abbrev", "HEAD~1", "HEAD"), CORPO, "BAIXA"), ())[0]

    def test_texto_com_acento_no_nome(self):
        (self.pasta / "docs/adr/decisão nova.md").write_text("y\n", encoding="utf-8")
        self.assertEqual(self.decisao(), porta.IDA_E_VOLTA)

    def test_mover_para_fora_da_lista_e_visto_como_apagar(self):
        (self.pasta / "docs/adr/a.md").rename(self.pasta / "a.md")
        self.assertEqual(self.decisao(), porta.SEM_VOLTA)

    def test_link_simbolico(self):
        (self.pasta / "docs/adr/b.md").symlink_to("/etc/passwd")
        self.assertEqual(self.decisao(), porta.SEM_VOLTA)


if __name__ == "__main__":
    unittest.main()
