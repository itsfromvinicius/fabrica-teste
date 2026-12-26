import contextlib
import unittest
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path
from unittest import mock

from scripts.posts_x import destino, marcar, marcas_do_robo, robo_pc, saiu, site, vps_partes, vps_postar, vps_tela
from scripts.posts_x.test_caminhos_e_checks import DoApp, png
from scripts.posts_x.test_site import navegador_existe
from scripts.posts_x.veredito_do_robo import veredito
from scripts.posts_x.x_falso_tela import TelaFalsa

RAIZ = Path(__file__).resolve().parents[2]
ROBO = f"""import sys
from pathlib import Path
sys.path.insert(0, {str(RAIZ)!r})
from scripts.posts_x import vps_partes, vps_postar
from scripts.posts_x.test_vps import navegador
pasta = Path(__file__).resolve().parents[1]
"""
LINHAS = "First line 🧪\n\nSecond line, não é?"


@contextlib.contextmanager
def navegador():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        aberto = pw.chromium.launch()
        pagina = aberto.new_page()
        pagina.set_default_timeout(8000)
        yield pagina
        aberto.close()


class ComVps(DoApp):
    def setUp(self):
        super().setUp()
        self.falso = TelaFalsa()
        self.addCleanup(self.falso.fechar)
        self.robo = vps_postar.Robo(self.pasta, self.pasta / "casa-vps", navegador, self.falso.base)
        esperas = {"ASSENTAR_MS": 50, "ESPERA_NA_TELA": 2, "ESPERA_NO_PERFIL": 1, "ESPERA_DA_THREAD": 2}
        for remendo in (mock.patch.multiple(vps_tela, **esperas), mock.patch.object(site, "ESPERA_MS", 3000)):
            remendo.start()
            self.addCleanup(remendo.stop)

    def guardar(self, imagem):
        nome = f"{sha256(imagem).hexdigest()[:12]}.png"
        (self.pasta / "revisar" / "img" / nome).write_bytes(imagem)
        return nome

    def post(self, *partes):
        prontas = []
        for n, (escrito, quantas) in enumerate(partes):
            nomes = [self.guardar(png(1200 + 10 * n + i, 675)) for i in range(quantas)]
            prontas.append({"texto": escrito, "imagem": nomes[0] if nomes else "", "imagens": nomes})
        primeira, *resto = prontas
        self.versao(**primeira, resposta=resto[0] if resto else None, mais=resto[1:])
        return [(p["texto"], len(p["imagens"])) for p in prontas]

    def enviar(self, falha=""):
        self.falso.falha = falha
        return vps_postar.enviar(self.robo, "a", vps_partes.selo(vps_partes.ler(self.pasta, "a")))

    def enviados(self):
        return [[(p["texto"], len(p["anexos"])) for p in envio] for envio in self.falso.envios]

    def anotadas(self):
        return [linha for linha in saiu.ler(self.pasta) if linha.get("por") == "robo-x"]


@unittest.skipUnless(navegador_existe(), "sem Chromium nem Playwright neste ambiente")
class PelaVps(ComVps):
    def test_cada_formato_sai_igual_uma_vez_e_com_print(self):
        formatos = (
            [(LINHAS, 0)],
            [("one", 1)],
            [("one", 4)],
            [("one", 0), ("two", 0)],
            [("one", 0), ("two", 1)],
            [("one", 0), ("two", 0), ("three", 0)],
            [("one", 1), ("two", 0), ("three", 1), ("four", 0)],
        )
        for formato in formatos:
            with self.subTest(formato):
                self.setUp()
                esperado = self.post(*formato)
                fase, _, links = veredito(self.enviar())
                self.assertEqual((fase, len(links), self.enviados()), ("saiu", len(formato), [esperado]))
                self.assertEqual([linha["id"] for linha in self.anotadas()], [um.rsplit("/", 1)[1] for um in links])
                self.assertEqual(len(list((self.pasta / vps_postar.PROVAS).glob("*.png"))), len(formato))

    def test_o_mesmo_post_nao_sai_duas_vezes(self):
        self.post(("one", 0))
        self.enviar()
        self.assertNotIn("SAIU", self.enviar())
        self.assertEqual(len(self.falso.envios), 1)

    def test_tela_estranha_antes_do_clique_nao_envia_nem_deixa_anotacao(self):
        self.post(("one", 1))
        for falha in ("texto", "rascunho", "imagem_some", "imagem_falhou", "imagem_presa", "coberto"):
            with self.subTest(falha):
                self.assertEqual(veredito(self.enviar(falha))[0], "nao_saiu")
                self.assertEqual((self.falso.envios, self.anotadas()), ([], []))
                self.assertFalse((self.pasta / destino.PARADO).exists())

    def test_aviso_do_x_para_o_robo(self):
        self.post(("one", 0))
        for falha in ("login", "acesso", "outra_conta", "verificacao_tarde", "captcha_tarde"):
            with self.subTest(falha):
                (self.pasta / destino.PARADO).unlink(missing_ok=True)
                self.assertEqual(veredito(self.enviar(falha))[0], "nao_saiu")
                self.assertEqual((self.falso.envios, self.anotadas()), ([], []))
                self.assertTrue((self.pasta / destino.PARADO).exists())
        self.assertIn("PARADO-vps", self.enviar())

    def test_sem_confirmacao_vira_duvida_e_nao_repete(self):
        for falha, achadas in (("perdido", 0), ("metade", 1)):
            with self.subTest(falha):
                self.setUp()
                self.post(("one", 0), ("two", 0))
                self.assertEqual(veredito(self.enviar(falha))[0], "duvida")
                self.assertEqual(sum(linha["link"] is not None for linha in self.anotadas()), achadas)
                self.assertNotIn("SAIU", self.enviar())
                self.assertEqual(len(self.falso.envios), 1)

    def test_post_que_so_aparece_no_perfil_e_achado(self):
        self.post(("one", 0))
        self.assertEqual(veredito(self.enviar("so_no_perfil"))[0], "saiu")

    def test_texto_trocado_depois_do_sim_nao_abre_o_x(self):
        self.post(("one", 0))
        selo = vps_partes.selo(vps_partes.ler(self.pasta, "a"))
        self.post(("other", 0))
        self.assertIn("selo", vps_postar.enviar(self.robo, "a", selo))
        self.assertEqual(self.falso.abertas, [])


@unittest.skipUnless(navegador_existe(), "sem Chromium nem Playwright neste ambiente")
class DoBotao(ComVps):
    def setUp(self):
        super().setUp()
        (self.pasta / destino.NOME).touch()
        simulado = self.pasta / destino.SIMULADO
        simulado.mkdir()
        (simulado / "partes.py").write_text(f"{ROBO}print(vps_partes.selo(vps_partes.ler(pasta, sys.argv[1])))\n", encoding="utf-8")
        robo = f"vps_postar.Robo(pasta, pasta / 'casa-vps', navegador, {self.falso.base!r})"
        (simulado / "postar.py").write_text(f"{ROBO}print(vps_postar.enviar({robo}, *sys.argv[1:]))\n", encoding="utf-8")
        self.lancados = []
        remendo = mock.patch.object(robo_pc, "lancar", lambda _, numero: self.lancados.append(numero) or True)
        remendo.start()
        self.addCleanup(remendo.stop)

    def marcar_robo(self):
        dia = marcar.agora_no_fuso(self.pasta) + timedelta(days=1)
        return self.pedir("agendar", caminho="site", dia=f"{dia:%Y-%m-%d}", hora="12:00")

    def saiu_pela_vps(self):
        robo_pc.rodar(self.pasta, "a", intervalo=0)
        robo = self.dados()["robo"]
        self.assertEqual((robo["estado"], len(robo["links"]), len(self.falso.envios)), ("saiu", len(self.falso.no_ar), 1))

    def test_postar_agora_sai_pela_vps_sem_perguntar_ao_pc(self):
        self.post(("one", 1), ("two", 1))
        with mock.patch.object(robo_pc.sonda_pc, "motivo", side_effect=AssertionError("perguntou ao PC")):
            self.assertIn("VPS", self.pedir("agora", caminho="site")["aviso"])
            self.saiu_pela_vps()

    def test_marcado_sai_pela_vps_na_hora_e_uma_vez(self):
        self.post(("one", 0), ("two", 1))
        self.assertIn("sem precisar do seu PC", self.marcar_robo()["aviso"])
        self.assertEqual(self.dados()["agenda"]["onde"], "vps")
        quando = datetime.fromisoformat(marcas_do_robo.ler(self.pasta)["a"]["quando"])
        for segundos, lancados in ((-1, []), (1, ["a"]), (6, ["a"])):
            with mock.patch.object(robo_pc, "_agora", lambda ate=quando + timedelta(seconds=segundos): ate):
                robo_pc.vigiar(self.pasta)
            self.assertEqual(self.lancados, lancados)
        with mock.patch.object(robo_pc, "_agora", lambda: quando + timedelta(seconds=7)):
            self.saiu_pela_vps()

    def test_sessao_caida_avisa_na_reserva_e_perto_da_hora_com_o_link(self):
        self.post(("one", 0))
        self.marcar_robo()
        (self.pasta / destino.SIMULADO / "sonda.txt").write_text(destino.SESSAO_CAIU, encoding="utf-8")
        quando = datetime.fromisoformat(marcas_do_robo.ler(self.pasta)["a"]["quando"])
        casa, avisos = self.pasta / "casa-vps", []
        casa.mkdir(exist_ok=True)
        (casa / "entrada.txt").write_text("https://entrar.exemplo/", encoding="utf-8")
        with mock.patch.object(destino, "CASA", casa), mock.patch.object(robo_pc, "_avisar", lambda _, frase: avisos.append(frase)):
            for minutos in (300, 299, 10, 9):
                with mock.patch.object(robo_pc, "_agora", lambda ate=quando - timedelta(minutes=minutos): ate):
                    robo_pc.vigiar(self.pasta)
        self.assertEqual(len(avisos), 2)
        self.assertTrue(all("AVISE O DONO" in a and "https://entrar.exemplo/" in a for a in avisos), avisos)
        self.assertEqual(self.lancados, [])

    def test_reserva_feita_para_o_pc_nao_muda_para_a_vps_sozinha(self):
        (self.pasta / destino.NOME).unlink()
        with mock.patch.object(robo_pc, "_selo_do_robo", return_value="s"):
            self.marcar_robo()
        (self.pasta / destino.NOME).touch()
        ficha = marcas_do_robo.ler(self.pasta)["a"]
        self.assertIn("mudou de lugar", robo_pc._impedido(self.pasta, "a", ficha))


if __name__ == "__main__":
    unittest.main()
