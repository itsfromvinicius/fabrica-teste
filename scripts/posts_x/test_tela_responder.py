import json
from urllib.parse import parse_qs, urlsplit

from scripts.posts_x import responder
from scripts.posts_x.test_responder import COISA, ComRascunhos
from scripts.posts_x.test_tela_pagina import Tela

LONGO = "Uma frase comprida sobre agentes que rodam a noite inteira. " * 4


class Responder(Tela):
    item, escrever, anotado = ComRascunhos.item, ComRascunhos.escrever, ComRascunhos.anotado

    def setUp(self):
        super().setUp()
        self.escrever(self.item("2006000000000000001", 1, texto=COISA), self.item("2006000000000000002", 5, texto=LONGO, autor="exemplo_bia"))
        self.contexto.route("https://x.com/**", lambda rota: rota.fulfill(body="x de mentira", content_type="text/html"))

    def entrar(self):
        self.abrir()
        self.ve(".abas b", "2")
        self.foto("responder-0-aba")
        self.pagina.click('.abas a[href="responder.html"]')
        self.pagina.wait_for_selector("article")

    def avisar(self, quando):
        arquivo = self.pasta.parent / responder.PASTA / "aviso.json"
        arquivo.write_text(json.dumps({"quando": quando, "ids": ["2006000000000000001", "2006000000000000002"]}), encoding="utf-8")

    def test_um_aviso_agrupado_que_some_depois_de_visto_e_volta_com_outro(self):
        self.avisar("2026-12-27T11:00:00+00:00")
        self.abrir()
        self.ve(".faixa.novos", "2 posts novos para responder.")
        self.assertEqual(self.pagina.locator(".faixa.novos").count(), 1)
        self.assertEqual(self.pagina.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
        self.foto("responder-0-aviso")
        self.pagina.click(".faixa.novos a")
        self.pagina.wait_for_selector("article")
        self.abrir()
        self.assertEqual(self.pagina.locator(".faixa.novos").count(), 0)
        self.avisar("2026-12-27T12:00:00+00:00")
        self.abrir()
        self.ve(".faixa.novos", "2 posts novos")

    def destino(self, numero, tipo):
        href = self.pagina.get_attribute(f'article[data-id="{numero}"] [data-tipo="{tipo}"] a', "href")
        return urlsplit(href).path, {chave: valor[0] for chave, valor in parse_qs(urlsplit(href).query).items()}

    def artigos(self, quantos):
        self.pagina.wait_for_function("n => document.querySelectorAll('article').length === n", arg=quantos)

    def test_cabe_no_celular_e_texto_de_terceiro_nao_vira_html(self):
        self.entrar()
        self.assertEqual(self.pagina.inner_text("article:first-of-type .dele"), COISA)
        self.assertEqual(self.pagina.evaluate("[window.furo, document.querySelectorAll('article img').length]"), [None, 0])
        self.assertEqual(self.pagina.locator("article:first-of-type .selo").all_inner_texts(), ["REPLY", "QUOTE"])
        ordem = "[...document.querySelector('article').querySelectorAll('.quem b, .quem a, .dele, .selo, textarea')].map(e => e.className || e.tagName)"
        self.assertEqual(self.pagina.evaluate(ordem), ["B", "A", "dele", "selo", "TEXTAREA", "selo", "TEXTAREA"])
        self.assertIn("há 1 h", self.pagina.inner_text("article:first-of-type .quem"))
        self.assertEqual(self.pagina.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
        baixos = "[...document.querySelectorAll('a, button')].filter(b => b.getBoundingClientRect().height < 44).map(b => b.textContent)"
        self.assertEqual(self.pagina.evaluate(baixos), [])
        self.foto("responder-1-lista")

    def test_o_texto_editado_vai_no_endereco_e_fica_ate_o_postei(self):
        self.entrar()
        numero = "2006000000000000001"
        self.pagina.fill(f'article[data-id="{numero}"] [data-tipo="reply"] textarea', "Mudei & pronto?")
        self.assertEqual(self.destino(numero, "reply"), ("/intent/post", {"in_reply_to": numero, "text": "Mudei & pronto?"}))
        link = f"https://x.com/exemplo_ana/status/{numero}"
        self.assertEqual(self.destino(numero, "quote")[1], {"text": "Saber onde parou é o difícil.", "url": link})
        with self.pagina.expect_popup() as aberta:
            self.pagina.click(f'article[data-id="{numero}"] [data-tipo="reply"] a')
        aberta.value.close()
        caixa = f'article[data-id="{numero}"] [data-tipo="reply"]'
        self.pagina.wait_for_selector(f"{caixa} .aberto")
        self.pagina.reload()
        self.pagina.wait_for_selector(f"{caixa} .aberto")
        self.assertEqual(self.pagina.input_value(f"{caixa} textarea"), "Mudei & pronto?")
        [linha] = self.anotado()
        self.assertEqual((linha["o_que"], linha["tipo"], linha["texto"]), ("usei", "reply", "Mudei & pronto?"))
        self.foto("responder-2-aberto-no-x")
        self.pagina.click(f'{caixa} [data-a="postei"]')
        self.pagina.wait_for_selector(caixa, state="detached")
        self.assertEqual([linha["o_que"] for linha in self.anotado()], ["usei", "postei"])

    def test_nao_serve_tira_da_lista_e_ate_esvaziar(self):
        self.entrar()
        self.pagina.click("article:first-of-type .nao")
        self.artigos(1)
        self.pagina.click("article:first-of-type .nao")
        self.ve(".nada", "Nada para responder")
        self.assertEqual([linha["o_que"] for linha in self.anotado()], ["nao_serve", "nao_serve"])
        self.foto("responder-3-vazia")
