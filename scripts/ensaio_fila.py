"""Fila de verdade no Actions, sem agente. Falsos: Porta e Registro da PR, postos verdes aqui. PRs: a entra, b quebra com a, c dá as 10 somas."""

import json
import os
import subprocess
import time
from unittest import mock

from scripts.fabrica import check_da_porta, mesclar, porta
from scripts.fabrica.comum import Recusa, gh

REPO, PRINCIPAL = os.environ["GITHUB_REPOSITORY"], os.environ["PRINCIPAL"]
NUMEROS = json.load(open("ensaio-fila.json", encoding="utf-8"))
assert PRINCIPAL == "ensaio-fila-base"


def ambiente(letra, volta=""):
    pr = gh(f"repos/{REPO}/pulls/{NUMEROS[letra]}")
    return pr, {**os.environ, "NUMERO": str(pr["number"]), "HEAD": pr["head"]["sha"], "GITHUB_RUN_ID": os.environ["GITHUB_RUN_ID"] + volta}


def novo_check(head, nome, corpo=""):
    dado = {"name": nome, "head_sha": head, "status": "completed", "conclusion": "success", "external_id": corpo, "output": {"title": "Ensaio da fila", "summary": "Posto pelo ensaio, sem revisão."}}
    gh(f"repos/{REPO}/check-runs", "--input", "-", entrada=json.dumps(dado))


def liberar(letra):
    pr, amb = ambiente(letra)
    head = pr["head"]["sha"]
    fim = time.monotonic() + 40 * 60
    while time.monotonic() < fim:
        um = check_da_porta.ultimos(REPO, head).get(mesclar.REGISTRO)
        if um and um["status"] == "completed":
            break
        time.sleep(15)
    novo_check(head, mesclar.REGISTRO)
    novo_check(head, check_da_porta.NOME, porta.marca_do_corpo(pr["body"]))
    gh(f"repos/{REPO}/issues/{pr['number']}/labels", "--input", "-", entrada=json.dumps({"labels": [mesclar.PRONTA]}))
    mesclar.esperar(amb)
    print("LIBERADA", letra, pr["number"], head)


def ponta():
    return mesclar.ponta(REPO, PRINCIPAL)


def nascidas(repo, ramo, soma):
    t0 = time.monotonic()
    mesclar.disparar(repo, ramo, soma)
    todas = gh(f"repos/{repo}/actions/workflows/{mesclar.SUITE}/runs?event=workflow_dispatch&branch={ramo}")["workflow_runs"]
    certas = [um for um in todas if um["head_sha"] == soma]
    print("SOMA", ramo, soma, "certas", [um["id"] for um in certas], "erradas", [(um["id"], um["head_sha"]) for um in todas if um["head_sha"] != soma], round(time.monotonic() - t0), "s")
    for um in todas:
        subprocess.run(["gh", "api", "-X", "POST", f"repos/{repo}/actions/runs/{um['id']}/cancel"], capture_output=True, check=False)


def main():
    for letra in "abc":
        liberar(letra)
    antes = ponta()
    mesclar.da_fila(mesclar.juntar)(ambiente("a")[1])
    print("ENTROU a", antes, "->", ponta())
    antes = ponta()
    try:
        mesclar.da_fila(mesclar.juntar)(ambiente("b")[1])
        print("ERRO: b entrou")
    except (Recusa, subprocess.CalledProcessError) as erro:
        print("VERMELHA b", type(erro).__name__, erro, getattr(erro, "stderr", ""), "principal igual", antes == ponta())
    with mock.patch.object(mesclar, "testar", nascidas), mock.patch.object(mesclar, "avancar", return_value=False), mock.patch.object(mesclar, "levar_os_checks"):
        for n in range(10):
            amb = ambiente("c", f"-{n}")[1]
            mesclar.tentar(amb, f"fila/{amb['NUMERO']}-{amb['GITHUB_RUN_ID']}")
    print("FIM principal igual", antes == ponta())


if __name__ == "__main__":
    main()
