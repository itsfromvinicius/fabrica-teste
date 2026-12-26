import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from scripts.freios.dependencias import pasta_comum
from scripts.freios.fronteiras_mapa import pastas_js

PROGRAMA = Path("scripts/freios/node_modules/dependency-cruiser/bin/dependency-cruiser.mjs")
MENOS_COLETA_DE_LIXO = "--max-semi-space-size=64"


def configuracao(caminhos, entradas):
    regras = [{"name": "ciclo", "severity": "error", "from": {}, "to": {"circular": True}}]
    for pasta in pastas_js(caminhos):
        livres = [f"^{re.escape(f'{pasta}/{nome}')}$" for nome in entradas.get(pasta, [])]
        dentro = f"^{re.escape(pasta)}/"
        destino = {"path": dentro, **({"pathNot": livres} if livres else {})}
        regras.append({"name": pasta, "severity": "error", "from": {"pathNot": dentro}, "to": destino})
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
