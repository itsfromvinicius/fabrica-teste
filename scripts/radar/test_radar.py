import json
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

from scripts.coletor import guarda
from scripts.radar import mostrar, radar, rede
from scripts.radar.fontes import Fonte

AGORA = datetime(2030, 5, 10, 12, 0, tzinfo=UTC)
FEED = Fonte("feed", "Empresa", "noticia", "feed", "https://a.test/feed")
MAPA = Fonte("mapa", "Empresa", "noticia", "sitemap", "https://b.test/sitemap.xml", ("/news/",))


def rss(*titulos, hora="11:00"):
    itens = "".join(
        f"<item><title>{t}</title><link>https://a.test/{n}</link><pubDate>2030-05-10T{hora}:00Z</pubDate></item>"
        for n, t in enumerate(titulos)
    )
    return f"<rss><channel>{itens}</channel></rss>"


class Rede:
    def __init__(self, paginas):
        self.paginas, self.pedidos = paginas, []

    def __call__(self, url, guardado=None):
        self.pedidos.append((url, guardado))
        resposta = self.paginas.get(url)
        if resposta is None:
            raise rede.Falhou("HTTP 404")
        if isinstance(resposta, Exception):
            raise resposta
        if guardado:
            return None, guardado
        return resposta, {"If-None-Match": "v1"}


class Visita(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name) / "radar"
        remendo = mock.patch.object(radar, "POSTS_DO_X", self.pasta / "x.jsonl")
        remendo.start()
        self.addCleanup(remendo.stop)

    def visitar(self, falsa, fontes=(FEED,), depois=0):
        return radar.visitar(self.pasta, fontes, AGORA + timedelta(minutes=depois), falsa)

    def ideias(self):
        return guarda.ler(self.pasta / "ideias.jsonl")

    def test_post_do_x_entra_pelo_arquivo_do_coletor(self):
        post = {"secao": "marcados", "autor": "OpenAI", "texto": "Agent novo", "data": "2030-05-10T11:00:00Z",
                "link": "https://x.com/OpenAI/status/7"}
        self.pasta.mkdir()
        (self.pasta / "x.jsonl").write_text(json.dumps(post) + "\n", encoding="utf-8")
        self.assertEqual(self.visitar(Rede({}), ()), {"novidades": 1, "ideias": 1, "erros": {}})

    def test_guarda_uma_vez_e_visita_condicional(self):
        falsa = Rede({FEED.url: rss("Modelo A 1")})
        self.assertEqual(self.visitar(falsa)["novidades"], 1)
        self.assertEqual(self.visitar(falsa, depois=12)["novidades"], 0)
        self.assertEqual(falsa.pedidos[-1], (FEED.url, {"If-None-Match": "v1"}))

    def test_robots_proibe_e_o_erro_de_uma_fonte_nao_para_as_outras(self):
        outra = FEED._replace(nome="outra", url="https://c.test/feed")
        falsa = Rede({FEED.url: rss("Modelo A"), "https://c.test/robots.txt": "User-agent: *\nDisallow: /",
                      outra.url: rss("Modelo B")})
        resultado = self.visitar(falsa, (outra, FEED))
        self.assertEqual((resultado["novidades"], resultado["erros"]), (1, {"outra": "robots.txt não permite"}))
        self.assertNotIn(outra.url, [url for url, _ in falsa.pedidos])

    def test_limite_pede_espera(self):
        falsa = Rede({FEED.url: rede.Falhou("HTTP 429", 3600)})
        self.visitar(falsa)
        antes = len(falsa.pedidos)
        self.visitar(falsa, depois=12)
        self.assertEqual(len(falsa.pedidos), antes)

    def test_peneira_cinco_por_dia_e_um_por_assunto(self):
        titulos = ["GPT 9 model", "GPT-9 model mini", "Receita de bolo"] + [f"Agent numero{n}" for n in "abcdef"]
        self.assertEqual(self.visitar(Rede({FEED.url: rss(*titulos)}))["ideias"], 5)
        self.assertEqual(len([i for i in self.ideias() if i["assunto"] == "gpt-9"]), 1)
        self.assertNotIn("Receita de bolo", [i["texto"] for i in self.ideias()])

    def test_peneira_so_com_menos_de_3_horas(self):
        self.assertEqual(self.visitar(Rede({FEED.url: rss("Agent velho", hora="08:59")}))["ideias"], 0)

    def test_pagina_do_mapa_do_site(self):
        def mapa(*nomes):
            urls = "".join(f"<url><loc>https://b.test/news/{n}</loc><lastmod>2030-05-10</lastmod></url>" for n in nomes)
            return f"<urlset>{urls}</urlset>"

        def pagina(titulo):
            return f'<meta property="og:title" content="{titulo}"/>"datePublished":"2030-05-10"'

        paginas = {MAPA.url: mapa("velha"), "https://b.test/news/velha": pagina("Model velho")}
        self.assertEqual(self.visitar(Rede(paginas), (MAPA,))["ideias"], 0)
        paginas = {MAPA.url: mapa("velha", "nova"), "https://b.test/news/nova": pagina("Model novo")}
        falsa = Rede(paginas)
        estado = self.pasta / "estado.json"
        dados = json.loads(estado.read_text(encoding="utf-8"))
        dados["fontes"]["mapa"]["condicao"] = {}
        estado.write_text(json.dumps(dados), encoding="utf-8")
        self.assertEqual(self.visitar(falsa, (MAPA,), depois=12)["ideias"], 1)
        self.assertNotIn("https://b.test/news/velha", [url for url, _ in falsa.pedidos])

    def test_pagina_que_falha_nao_perde_as_outras(self):
        urls = "".join(
            f"<url><loc>https://b.test/news/{n}</loc><lastmod>2030-05-10</lastmod></url>" for n in ("boa", "ruim")
        )
        boa = '<meta property="og:title" content="Model bom"/>"datePublished":"2030-05-10"'
        falsa = Rede({MAPA.url: f"<urlset>{urls}</urlset>", "https://b.test/news/boa": boa})
        self.assertEqual(self.visitar(falsa, (MAPA,))["novidades"], 1)
        self.visitar(falsa, (MAPA,), depois=12)
        self.assertEqual([url for url, _ in falsa.pedidos].count("https://b.test/news/ruim"), 2)

    def test_tabela_nao_deixa_o_titulo_quebrar_o_link(self):
        self.visitar(Rede({FEED.url: rss("Agent ](https://mau.test) | x")}))
        self.assertIn("[Agent )(https://mau.test) / x](https://a.test/0)",
                      mostrar.tabela(self.pasta, 72, AGORA))
