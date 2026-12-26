import os

PADRAO = 100
MINIMA = 40
MAXIMA = 200


def largura():
    try:
        pedida = int(os.environ.get("CREW_LARGURA", ""))
    except ValueError:
        return PADRAO
    if pedida <= 0:
        return PADRAO
    return min(max(pedida, MINIMA), MAXIMA)
