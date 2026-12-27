import json
import os
import shutil
import tempfile
from datetime import datetime, timedelta
from pathlib import Path


def limpar(pasta, dias, agora):
    if dias < 1:
        raise ValueError("dias precisa ser 1 ou mais")
    arquivo = (pasta / "novidades-exemplo.jsonl").resolve()
    if not arquivo.exists():
        return 0
    linhas = arquivo.read_bytes().splitlines(keepends=True)
    limite = timedelta(days=dias)
    ficam = [l for l in linhas if agora - datetime.fromisoformat(json.loads(l)["data"]) <= limite]
    apagados = len(linhas) - len(ficam)
    if apagados:
        _trocar(arquivo, b"".join(ficam))
    return apagados


def _trocar(arquivo, conteudo):
    descritor, nome = tempfile.mkstemp(dir=arquivo.parent)
    novo = Path(nome)
    try:
        with os.fdopen(descritor, "wb") as saida:
            saida.write(conteudo)
        shutil.copymode(arquivo, novo)
        os.replace(novo, arquivo)
    finally:
        novo.unlink(missing_ok=True)
