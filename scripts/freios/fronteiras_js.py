import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from scripts.freios.dependencias import pasta_comum
from scripts.freios.fronteiras_mapa import entradas_js, pastas_js

PROGRAMA = Path("scripts/freios/node_modules/dependency-cruiser/bin/dependency-cruiser.mjs")
MENOS_COLETA_DE_LIXO = "--max-semi-space-size=64"


def _regra(modulo, inicios, livres):
    dentro = [f"^{re.escape(inicio)}" for inicio in inicios]
    destino = {"path": dentro, **({"pathNot": [f"^{re.escape(livre)}$" for livre in livres]} if livres else {})}
    return {"name": modulo, "severity": "error", "from": {"pathNot": dentro}, "to": destino}


def configuracao(caminhos, entradas, prefixos):
    modulos = {**{pasta: [f"{pasta}/"] for pasta in pastas_js(caminhos)}, **prefixos}
    regras = [{"name": "ciclo", "severity": "error", "from": {}, "to": {"circular": True}}]
    regras += [_regra(modulo, inicios, entradas_js(modulo, entradas, prefixos)) for modulo, inicios in modulos.items()]
    return {"forbidden": regras, "options": {"doNotFollow": {"path": "node_modules"}, "tsPreCompilationDeps": True}}


def instalado(raiz):
    return (Path(raiz) / PROGRAMA).is_file() and shutil.which("node") is not None


def rodar(repositorio, raiz, arquivo, alvos):
    compilado = pasta_comum(repositorio) / "freios-dependencias" / "node-compilado"
    ambiente = {**os.environ, "NODE_COMPILE_CACHE": str(compilado)}
    comando = [
        "node",
        MENOS_COLETA_DE_LIXO,
        str(Path(repositorio) / PROGRAMA),
        "--config",
        str(arquivo),
        "--output-type",
        "json",
        "--",
        *alvos,
    ]
    return subprocess.run(
        comando, cwd=raiz, env=ambiente, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False
    )


def violacoes(resposta):
    resumo = json.loads(resposta.stdout)["summary"]
    if not resumo["totalCruised"]:
        raise ValueError("nenhum arquivo foi lido")
    return [(v["from"], v["to"], v["rule"]["name"]) for v in resumo["violations"]]
