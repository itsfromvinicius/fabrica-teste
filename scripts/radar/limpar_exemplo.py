import json
from datetime import datetime, timedelta

from scripts.coletor import guarda

ARQUIVO = "novidades-exemplo.jsonl"


def _momento(linha):
    try:
        quando = datetime.fromisoformat(json.loads(linha)["data"])
    except (ValueError, KeyError, TypeError):
        return None
    return quando if quando.tzinfo else None


def limpar(pasta, dias, agora):
    if dias < 1:
        raise ValueError("dias precisa ser 1 ou mais")
    arquivo = pasta / ARQUIVO
    if not arquivo.exists():
        return 0
    limite = agora - timedelta(days=dias)
    with guarda.tranca(pasta):
        with open(arquivo, encoding="utf-8", newline="\n") as aberto:
            linhas = list(aberto)
        ficam = [linha for linha in linhas if (quando := _momento(linha)) is None or quando >= limite]
        apagados = len(linhas) - len(ficam)
        if apagados:
            guarda.trocar(arquivo, "".join(ficam))
    return apagados
