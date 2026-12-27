import json
import re

from scripts.coletor import filtro, segredo
from scripts.posts_x import responder

ARQUIVO = "pedidos-pendentes.json"
CHAVE = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,95}")
CAMPOS = {"pedido", "tipo", "versao", "texto", "truncado", "estado", "revisado"}
LINK = re.compile(r"(?i)(?:\b[a-z]+://|\bwww\.|\b(?:x|twitter)\.com/|\bt\.co/)")


def _unico(pares):
    objeto = dict(pares)
    if len(objeto) != len(pares):
        raise ValueError
    return objeto


def _texto(texto):
    return (
        isinstance(texto, str)
        and texto.strip()
        and not LINK.search(texto)
        and segredo.sem_segredo(texto) == texto == filtro.sem_contato(texto)
    )


def _estrutura(item):
    return (
        set(item) == CAMPOS
        and type(item["versao"]) is int
        and item["versao"] > 0
        and type(item["truncado"]) is bool
        and type(item["revisado"]) is bool
        and item["tipo"] in responder.BOTOES
    )


def _atual(versoes):
    if not all(_estrutura(item) for item in versoes):
        return None
    if len({item["tipo"] for item in versoes}) != 1:
        return None
    por_versao = {}
    for item in versoes:
        if por_versao.setdefault(item["versao"], item) != item or item["estado"] != "pendente":
            return None
    ultima = por_versao[max(por_versao)]
    if not ultima["revisado"] or not _texto(ultima["texto"]):
        return None
    return {k: ultima[k] for k in ("pedido", "tipo", "versao", "texto", "truncado")}


def ler(arquivo):
    try:
        if arquivo.is_symlink() or not arquivo.is_file():
            return []
        dados = json.loads(arquivo.read_text(encoding="utf-8"), object_pairs_hook=_unico)
        if set(dados) != {"pendentes"} or not isinstance(dados["pendentes"], list):
            return []
        grupos = {}
        for item in dados["pendentes"]:
            chave = item.get("pedido")
            if isinstance(chave, str) and CHAVE.fullmatch(chave):
                grupos.setdefault(chave, []).append(item)
        return [v for grupo in grupos.values() if (v := _atual(grupo))]
    except (OSError, ValueError, AttributeError, TypeError, RecursionError):
        return []


def dados(pagina):
    pasta = pagina.server.pasta
    arquivo = pasta.parent / responder.PASTA / ARQUIVO
    if not arquivo.is_file() or pagina._impedido(False):
        return responder.dados(pasta)
    antes = ler(arquivo)
    normais = responder.dados(pasta)
    depois = ler(arquivo)
    return normais | {"pendentes": [item for item in antes if item in depois]}
