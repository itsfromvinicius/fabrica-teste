"""Remoção de acentos."""

import unicodedata


def _acento(c):
    return "\u0300" <= c <= "\u036f"


def sem_acentos(texto):
    """'Ação' vira 'Acao'."""
    saida = []
    apos_letra = False
    for c in texto:
        if apos_letra and _acento(c):  # texto já decomposto (NFD)
            continue
        base, *marcas = unicodedata.normalize("NFD", c)
        apos_letra = base.isalpha()
        saida.append(base if apos_letra and all(map(_acento, marcas)) else c)
    return "".join(saida)
