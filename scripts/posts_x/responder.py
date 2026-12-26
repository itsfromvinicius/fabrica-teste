import json
import os
import re
from datetime import datetime, timedelta, timezone

from scripts.coletor import guarda
from scripts.posts_x import marcar, revisar

PASTA = "robo-coleta"
DIA = timedelta(days=1)
FOLGA = timedelta(minutes=5)
LINK = re.compile(r"https://x\.com/[A-Za-z0-9_]{1,15}/status/([0-9]{1,19})")
BOTOES = ("reply", "quote")
MAIOR_TEXTO = 280


def _linhas(arquivo):
    if not arquivo.exists():
        return
    with open(arquivo, encoding="utf-8", errors="replace") as abertas:
        for linha in abertas:
            try:
                yield json.loads(linha)
            except ValueError:
                continue


def _toques(pasta):
    usados = {}
    for toque in _linhas(pasta.parent / PASTA / "retorno.jsonl"):
        if isinstance(toque, dict):
            o_que = toque.get("tipo") if toque.get("o_que") == "usei" else toque.get("o_que")
            usados.setdefault(str(toque.get("id")), set()).add(str(o_que))
    return usados


def _do_dia(pasta, dia):
    arquivo = pasta.parent / PASTA / "rascunhos" / f"{dia:%Y-%m-%d}.json"
    if not arquivo.exists():
        return []
    try:
        crus = json.loads(arquivo.read_text(encoding="utf-8"))["sininho"]
    except (ValueError, KeyError, TypeError):
        return None
    return crus if isinstance(crus, list) else None


def _publicado(cru, agora):
    try:
        momento = guarda.momento(cru["publicado_em"])
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    return momento if agora - DIA < momento <= agora + FOLGA else None


def _item(cru, agora, usados):
    if not isinstance(cru, dict):
        return None
    link = LINK.fullmatch(str(cru.get("link")))
    momento = _publicado(cru, agora)
    if not link or link[1] != cru.get("id") or not momento or "nao_serve" in usados.get(link[1], ()):
        return None
    rascunhos = {tipo: str(cru[tipo]) for tipo in BOTOES if cru.get(tipo) and tipo not in usados.get(link[1], ())}
    if not rascunhos:
        return None
    campos = {chave: str(cru.get(chave, "")) for chave in ("id", "link", "autor", "texto")}
    return campos | {"publicado_em": momento.astimezone(timezone.utc).isoformat(), "rascunhos": rascunhos}


def _aviso(pasta, itens):
    try:
        lido = json.loads((pasta.parent / PASTA / "aviso.json").read_text(encoding="utf-8"))
        quando, ids = str(lido["quando"]), {str(numero) for numero in lido["ids"]}
    except (OSError, ValueError, KeyError, TypeError):
        return None
    novos = len(ids & set(itens))
    return {"quando": quando, "novos": novos} if novos else None


def dados(pasta):
    agora = marcar.agora_no_fuso(pasta)
    usados, itens, falha = _toques(pasta), {}, False
    for dia in (agora - DIA, agora):
        crus = _do_dia(pasta, dia)
        falha = falha or crus is None
        for item in filter(None, (_item(cru, agora, usados) for cru in crus or [])):
            itens[item["id"]] = item
    novos = sorted(itens.values(), key=lambda item: item["publicado_em"], reverse=True)
    return {"itens": novos, "falha": falha, "aviso": _aviso(pasta, itens)}


def resumo(pasta):
    lido = dados(pasta)
    return {"responder": len(lido["itens"]), "aviso_responder": lido["aviso"]}


def _usei(item, pedido):
    tipo, texto = pedido.get("tipo"), pedido.get("texto")
    if tipo not in item["rascunhos"] or not isinstance(texto, str) or not 0 < len(texto.strip()) <= MAIOR_TEXTO:
        raise revisar.Recusa("não anotei: texto vazio, grande demais ou botão que já foi usado")
    return {"tipo": tipo, "texto": texto}


def registrar(pasta, pedido):
    item = next((item for item in dados(pasta)["itens"] if item["id"] == pedido.get("id")), None)
    o_que = pedido.get("o_que")
    if not item or o_que not in ("usei", "nao_serve"):
        raise revisar.Recusa("este já saiu da lista")
    linha = {"id": item["id"], "autor": item["autor"], "o_que": o_que}
    if o_que == "usei":
        linha |= _usei(item, pedido)
    linha["quando"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    arquivo = guarda.pasta_privada(pasta.parent / PASTA) / "retorno.jsonl"
    with open(os.open(arquivo, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600), "a", encoding="utf-8") as aberto:
        aberto.write(json.dumps(linha, ensure_ascii=False) + "\n")
    return {}
