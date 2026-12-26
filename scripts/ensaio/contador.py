import json
import os
import re
import shutil
import subprocess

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


class SemNode(RuntimeError):
    pass


def ler_pagina():
    with open(PAGINA, encoding="utf-8") as arquivo:
        return arquivo.read()


def roteiro_da_pagina(html=None):
    [roteiro] = re.findall(r"<script>(.*?)</script>", html or ler_pagina(), re.S)
    return roteiro


def clicar(cliques, html=None):
    node = shutil.which("node")
    if not node:
        raise SemNode("node não está no PATH")
    programa = DOM_FALSO + roteiro_da_pagina(html) + RODAR % json.dumps(list(cliques))
    saida = subprocess.run([node, "-e", programa], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(saida.stdout)
