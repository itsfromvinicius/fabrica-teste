import hashlib
import json
from copy import deepcopy

ESCALA = ("contradiz a intenção", "problema grave", "fraco", "cumpre", "forte", "referência")
VERSAO = "escrita-1"


def _selo(dados):
    serial = json.dumps(dados, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(serial.encode()).hexdigest()


def _texto(valor):
    return isinstance(valor, str) and bool(valor.strip())


def _base(entrada):
    if not isinstance(entrada, dict) or not isinstance(entrada.get("pecas"), list):
        raise ValueError("esperava peças em lista")
    campos = [entrada.get(k) for k in ("versao", "formato", "contexto", "regras")]
    if not all(_texto(c) for c in campos):
        raise ValueError("faltam versão, formato, contexto ou regras")
    return [VERSAO, *campos]


def _pecas(entrada):
    pecas = {}
    for peca in entrada["pecas"]:
        if not isinstance(peca, dict) or not all(_texto(peca.get(k)) for k in ("id", "tipo")):
            raise ValueError("peça sem id ou tipo")
        if peca["id"] in pecas or not isinstance(peca.get("texto"), str):
            raise ValueError("peça repetida ou sem texto")
        pecas[peca["id"]] = {k: peca[k] for k in ("id", "tipo", "texto")}
    return list(pecas.values())


def chave(entrada):
    return _selo([_base(entrada), _pecas(entrada)])


def _chaves(entrada):
    base = _base(entrada)
    pecas = _pecas(entrada)
    return {
        p["id"]: _selo([base, pecas[i - 1] if i else None, p, pecas[i + 1] if i + 1 < len(pecas) else None])
        for i, p in enumerate(pecas)
    }


def chave_peca(entrada, identificador):
    return _chaves(entrada)[identificador]


def _validar(item, humano):
    origens = ("dono",) if humano else ("modelo", "regra")
    if not _texto(item.get("criterio")) or item.get("origem") not in origens:
        raise ValueError("critério ou origem inválidos")
    nota = item.get("nota")
    if nota is not None and (type(nota) is not int or nota not in range(len(ESCALA))):
        raise ValueError("nota deve ser inteira de 0 a 5 ou nula")
    if (
        not humano
        and nota is not None
        and not all(_texto(item.get(k)) for k in ("trecho", "justificativa", "alternativa"))
    ):
        raise ValueError("nota sugerida sem evidência, justificativa ou alternativa")


def _anexar(pecas, item, campo, vencidas):
    if not isinstance(item, dict) or not _texto(item.get("peca")):
        raise ValueError("registro sem identificação da peça")
    peca = pecas.get(item["peca"])
    if not peca or peca["chave"] != item.get("chave"):
        vencidas.append(item)
        return
    _validar(item, campo == "notas")
    if item.get("trecho") and item["trecho"] not in peca["texto"]:
        raise ValueError("trecho fora da peça")
    peca[campo].append(item)


def relatorio(entrada):
    chaves = _chaves(entrada)
    pecas = {p["id"]: dict(p, chave=chaves[p["id"]], avaliacoes=[], notas=[]) for p in _pecas(entrada)}
    vencidas = []
    for campo in ("avaliacoes", "notas"):
        registros = entrada.get(campo, [])
        if not isinstance(registros, list):
            raise ValueError("histórico inválido")
        for item in registros:
            _anexar(pecas, deepcopy(item), campo, vencidas)
    return {
        "versao": entrada["versao"],
        "formato": entrada["formato"],
        "chave": chave(entrada),
        "pecas": list(pecas.values()),
        "vencidas": vencidas,
    }
