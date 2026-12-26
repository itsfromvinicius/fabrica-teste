import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from scripts.mutar import diff

MOLDE = "scripts/mutar/remoto.yml"
WORKFLOW = ".github/workflows/mutar-remoto.yml"
PRAZO_S = 2400
ESPERA_S = 10
DO_ENVIO = ("segredo", "dados_pessoais", "binario")


class Falhou(RuntimeError):
    pass


def repositorio(raiz):
    url = diff.git(raiz, "remote", "get-url", "origin").strip()
    achado = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", url)
    if not achado:
        raise Falhou("o origin não é um repositório do GitHub")
    return achado[1]


def _conferir_o_envio(raiz, ambiente):
    comando = [sys.executable, "scripts/freios/freios.py", "--commit"]
    for verificacao in DO_ENVIO:
        comando += ["--so", verificacao]
    feito = subprocess.run(comando, cwd=raiz, env=ambiente, capture_output=True, text=True, check=False)
    if feito.returncode:
        raise Falhou(f"nada foi enviado, o repositório é público e os freios recusaram:\n{feito.stdout}{feito.stderr}")


def montar_commit(raiz, base, pasta):
    ambiente = os.environ | {"GIT_INDEX_FILE": str(Path(pasta, "indice"))}
    diff.git(raiz, "read-tree", "HEAD", env=ambiente)
    diff.git(raiz, "add", "-u", env=ambiente)
    novos = diff.novos(raiz)
    codigo = [c for c in novos if Path(c).suffix in diff.PYTHON | diff.JS | {".json"}]
    if codigo:
        diff.git(raiz, "add", "--", *codigo, env=ambiente)
    _conferir_o_envio(raiz, ambiente)
    molde = Path(raiz, MOLDE).read_text(encoding="utf-8").replace("__BASE__", base)
    blob = diff.git(raiz, "hash-object", "-w", "--stdin", entrada=molde).strip()
    diff.git(raiz, "update-index", "--add", "--cacheinfo", f"100644,{blob},{WORKFLOW}", env=ambiente)
    arvore = diff.git(raiz, "write-tree", env=ambiente).strip()
    commit = diff.git(raiz, "commit-tree", arvore, "-p", "HEAD", "-m", "mutar: rodada descartavel").strip()
    return commit, sorted(set(novos) - set(codigo))


def gh(*args):
    feito = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    if feito.returncode:
        raise Falhou(f"gh {args[0]} {args[1]} falhou: {feito.stderr.strip()}")
    return feito.stdout


def esperar(repo, ramo, dormir=time.sleep, chamar=gh):
    fim = time.monotonic() + PRAZO_S
    while time.monotonic() < fim:
        rodadas = json.loads(chamar("run", "list", "-R", repo, "--branch", ramo, "--json", "databaseId,status,url"))
        if rodadas and rodadas[0]["status"] == "completed":
            return rodadas[0]
        dormir(ESPERA_S)
    raise Falhou(f"a rodada do ramo {ramo} não terminou em {PRAZO_S} s")


def _baixar(repo, rodada, pasta, chamar):
    try:
        chamar("run", "download", str(rodada["databaseId"]), "-R", repo, "-n", "mutar", "-D", pasta)
        return json.loads(Path(pasta, "mutar.json").read_text(encoding="utf-8"))
    except (Falhou, OSError, ValueError):
        raise Falhou(f"a rodada terminou sem relatório: {rodada['url']}") from None


def _cancelar(repo, ramo, chamar):
    for rodada in json.loads(chamar("run", "list", "-R", repo, "--branch", ramo, "--json", "databaseId,status")):
        if rodada["status"] != "completed":
            chamar("run", "cancel", str(rodada["databaseId"]), "-R", repo)


@dataclass(frozen=True)
class Ganchos:
    avisar: Callable
    dormir: Callable = time.sleep
    chamar: Callable = gh


def _acompanhar(repo, ramo, pasta, ganchos):
    dormir, chamar, avisar = ganchos.dormir, ganchos.chamar, ganchos.avisar
    terminou = False
    try:
        avisar(f"rodando no Actions, ramo {ramo}")
        rodada = esperar(repo, ramo, dormir, chamar)
        terminou = True
        avisar(f"rodada: {rodada['url']}")
        return _baixar(repo, rodada, pasta, chamar)
    finally:
        if not terminou:
            _cancelar(repo, ramo, chamar)


def rodar(raiz, base, ganchos):
    repo = repositorio(raiz)
    with tempfile.TemporaryDirectory(prefix="mutar-envio-") as pasta:
        commit, fora = montar_commit(raiz, base, pasta)
        if fora:
            ganchos.avisar(f"não enviei os arquivos novos que não são código: {', '.join(fora)}")
        ramo = f"medida/mutar-{commit[:12]}"
        diff.git(raiz, "push", "-q", "origin", f"{commit}:refs/heads/{ramo}")
        try:
            return _acompanhar(repo, ramo, pasta, ganchos)
        finally:
            diff.git(raiz, "push", "-q", "origin", "--delete", ramo)
