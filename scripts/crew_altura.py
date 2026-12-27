import os

PADRAO, MINIMA, MAXIMA = 40, 10, 100


def altura():
    try:
        pedida = int(os.environ.get("CREW_ALTURA", ""))
    except ValueError:
        return PADRAO
    if pedida <= 0:
        return PADRAO
    return min(max(pedida, MINIMA), MAXIMA)
