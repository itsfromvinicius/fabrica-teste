import shutil
import unittest
from html.parser import HTMLParser

from scripts.ensaio import contador


class Textos(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pilha, self.achados = [], []

    def handle_starttag(self, tag, atributos):
        self.pilha.append((tag, dict(atributos)))

    def handle_endtag(self, tag):
        if self.pilha:
            self.pilha.pop()

    def handle_data(self, dado):
        if dado.strip() and self.pilha:
            tag, atributos = self.pilha[-1]
            self.achados.append((tag, atributos.get("id"), dado.strip(), "disabled" in atributos))


def textos():
    leitor = Textos()
    leitor.feed(contador.ler_pagina())
    return leitor.achados


class APagina(unittest.TestCase):
    def test_tem_titulo_contagem_e_os_dois_botoes(self):
        achados = textos()
        self.assertIn(("h1", None, "Contador de cortes", False), achados)
        self.assertIn(("p", "cortes", "Cortes: 0", False), achados)
        self.assertIn(("button", "somar", "Somar corte", False), achados)
        self.assertIn(("button", "zerar", "Zerar", True), achados)

    def test_nao_carrega_nada_de_fora(self):
        html = contador.ler_pagina()
        for marca in ("<script src", "<link", "@import", "http://", "https://"):
            self.assertNotIn(marca, html)


@unittest.skipUnless(shutil.which("node"), "node não está no PATH")
class OsCliques(unittest.TestCase):
    def test_tres_cliques_em_somar_mostram_tres(self):
        estados = contador.clicar(["somar"] * 3)
        self.assertEqual([e["texto"] for e in estados], ["Cortes: 0", "Cortes: 1", "Cortes: 2", "Cortes: 3"])
        self.assertFalse(estados[-1]["zerar_desativado"])

    def test_zerar_volta_a_zero_e_se_desativa(self):
        final = contador.clicar(["somar"] * 3 + ["zerar"])[-1]
        self.assertEqual(final, {"texto": "Cortes: 0", "zerar_desativado": True})

    def test_zerar_comeca_desativado_e_somar_volta_a_contar_depois_de_zerar(self):
        estados = contador.clicar(["zerar", "somar", "zerar", "somar", "somar"])
        self.assertEqual(estados[0], {"texto": "Cortes: 0", "zerar_desativado": True})
        self.assertEqual(estados[1], estados[0])
        self.assertEqual(estados[-1], {"texto": "Cortes: 2", "zerar_desativado": False})


if __name__ == "__main__":
    unittest.main()
