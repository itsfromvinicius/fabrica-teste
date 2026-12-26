import json
import os
import re
import shutil
import subprocess
import unittest
from html.parser import HTMLParser

PAGINA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "contador", "index.html")

DOM_FALSO = """
const elementos = {};
function elemento(id) {
  return elementos[id] ||= { id, textContent: "", disabled: false, ouvintes: [],
    addEventListener(tipo, f) { if (tipo === "click") this.ouvintes.push(f); } };
}
elemento("cortes").textContent = "Cortes: 0";
elemento("zerar").disabled = true;
globalThis.document = { getElementById: elemento };
const estado = () => ({ texto: elementos.cortes.textContent, zerar_desativado: elementos.zerar.disabled });
"""

RODAR = """
const estados = [estado()];
for (const id of %s) {
  if (!elementos[id].disabled) elementos[id].ouvintes.forEach((f) => f());
  estados.push(estado());
}
process.stdout.write(JSON.stringify(estados));
"""


def ler_pagina():
    with open(PAGINA, encoding="utf-8") as arquivo:
        return arquivo.read()


def roteiro_da_pagina():
    [roteiro] = re.findall(r"<script>(.*?)</script>", ler_pagina(), re.S)
    return roteiro


def clicar(cliques):
    programa = DOM_FALSO + roteiro_da_pagina() + RODAR % json.dumps(list(cliques))
    saida = subprocess.run(["node", "-e", programa], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(saida.stdout)



class LeitorDeTextos(HTMLParser):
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
    leitor = LeitorDeTextos()
    leitor.feed(ler_pagina())
    return leitor.achados


class APagina(unittest.TestCase):
    def test_tem_titulo_contagem_e_os_dois_botoes(self):
        achados = textos()
        self.assertIn(("h1", None, "Contador de cortes", False), achados)
        self.assertIn(("p", "cortes", "Cortes: 0", False), achados)
        self.assertIn(("button", "somar", "Somar corte", False), achados)
        self.assertIn(("button", "zerar", "Zerar", True), achados)

    def test_nao_carrega_nada_de_fora(self):
        html = ler_pagina()
        for marca in ("<script src", "<link", "@import", "http://", "https://"):
            self.assertNotIn(marca, html)


@unittest.skipUnless(shutil.which("node"), "node não está no PATH")
class OsCliques(unittest.TestCase):
    def test_tres_cliques_em_somar_mostram_tres(self):
        estados = clicar(["somar"] * 3)
        self.assertEqual([e["texto"] for e in estados], ["Cortes: 0", "Cortes: 1", "Cortes: 2", "Cortes: 3"])
        self.assertFalse(estados[-1]["zerar_desativado"])

    def test_zerar_volta_a_zero_e_se_desativa(self):
        final = clicar(["somar"] * 3 + ["zerar"])[-1]
        self.assertEqual(final, {"texto": "Cortes: 0", "zerar_desativado": True})

    def test_zerar_comeca_desativado_e_somar_volta_a_contar_depois_de_zerar(self):
        estados = clicar(["zerar", "somar", "zerar", "somar", "somar"])
        self.assertEqual(estados[0], {"texto": "Cortes: 0", "zerar_desativado": True})
        self.assertEqual(estados[1], estados[0])
        self.assertEqual(estados[-1], {"texto": "Cortes: 2", "zerar_desativado": False})


if __name__ == "__main__":
    unittest.main()
