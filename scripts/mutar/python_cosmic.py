import json
import shutil
import subprocess
from pathlib import Path

ESTADOS = {"killed": "morto", "survived": "vivo", "incompetent": "invalido"}


def _cosmic(copia, *args):
    subprocess.run([shutil.which("cosmic-ray") or "cosmic-ray", *args], cwd=copia, check=True)


def configuracao(arquivo, comando, limite_s):
    return (
        "[cosmic-ray]\n"
        f"module-path = {json.dumps(arquivo)}\n"
        f"timeout = {limite_s}\n"
        "excluded-modules = []\n"
        f"test-command = {json.dumps(comando)}\n"
        '[cosmic-ray.distributor]\nname = "local"\n'
    )


def toca(mutacao, linhas):
    return not linhas.isdisjoint(range(mutacao.start_pos[0], mutacao.end_pos[0] + 1))


def _descartar(banco, linhas):
    from cosmic_ray.work_item import WorkerOutcome, WorkResult

    itens = list(banco.work_items)
    fora = [item.job_id for item in itens if not any(toca(m, linhas) for m in item.mutations)]
    if fora:
        banco.set_multiple_results(fora, WorkResult(worker_outcome=WorkerOutcome.SKIPPED, output="fora das linhas mudadas"))
    return len(itens), {item.job_id: item.mutations[0] for item in itens if item.job_id not in set(fora)}


def trecho_do_diff(texto):
    tirada, posta = [], []
    for linha in (texto or "").splitlines():
        if linha.startswith("-") and not linha.startswith("---"):
            tirada.append(linha[1:].strip())
        elif linha.startswith("+") and not linha.startswith("+++"):
            posta.append(linha[1:].strip())
    return " ".join(tirada), " ".join(posta)


def _mutante(arquivo, spec, resultado):
    codigo, mutacao = trecho_do_diff(resultado.diff if resultado else "")
    desfecho = resultado.test_outcome if resultado else None
    return {
        "arquivo": arquivo,
        "linha": spec.start_pos[0],
        "operador": spec.operator_name,
        "codigo": codigo,
        "mutacao": mutacao,
        "estado": ESTADOS.get(getattr(desfecho, "value", None), "nao_rodado"),
    }


def mutar(pedido):
    from cosmic_ray.work_db import WorkDB, use_db

    copia, arquivo = pedido.copia, pedido.arquivo
    pasta = Path(copia).parent
    cfg, sessao = pasta / "cosmic.toml", pasta / "cosmic.sqlite"
    sessao.unlink(missing_ok=True)
    cfg.write_text(configuracao(arquivo, pedido.comando, pedido.limite_s), encoding="utf-8")
    _cosmic(copia, "init", str(cfg), str(sessao))
    with use_db(sessao, WorkDB.Mode.open) as banco:
        total, ficam = _descartar(banco, pedido.linhas)
    if ficam:
        _cosmic(copia, "exec", str(cfg), str(sessao))
    with use_db(sessao, WorkDB.Mode.open) as banco:
        resultados = dict(banco.results)
    return total, [_mutante(arquivo, spec, resultados.get(job)) for job, spec in ficam.items()]
