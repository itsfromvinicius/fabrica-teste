import json
from datetime import datetime, timedelta

from scripts.coletor import guarda

ARQUIVO = "novidades-exemplo.jsonl"


def _data_com_fuso(linha):
    try:
        quando = datetime.fromisoformat(json.loads(linha.decode("utf-8-sig"))["data"])
    except (ValueError, KeyError, TypeError):
        return None
    return quando if quando.tzinfo else None


def limpar(pasta, dias, agora):
    if dias < 1:
        raise ValueError("dias precisa ser 1 ou mais")
    arquivo = pasta / ARQUIVO
    if not arquivo.exists():
        return 0
    prazo = timedelta(days=dias)
    with guarda.tranca(pasta):
        with open(arquivo, "rb") as aberto:
            linhas = list(aberto)
        ficam = [linha for linha in linhas if (quando := _data_com_fuso(linha)) is None or agora - quando <= prazo]
        apagados = len(linhas) - len(ficam)
        if apagados:
            guarda.trocar(arquivo, b"".join(ficam))
    return apagados
