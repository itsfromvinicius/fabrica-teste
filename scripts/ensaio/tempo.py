import math


def tempo_legivel(segundos):
    if segundos < 0:
        raise ValueError(f"duração negativa: {segundos}")
    total = math.floor(segundos)
    horas, resto = divmod(total, 3600)
    minutos, segs = divmod(resto, 60)
    partes = [f"{valor} {unidade}" for valor, unidade in ((horas, "h"), (minutos, "min"), (segs, "s")) if valor]
    return " ".join(partes) or "0 s"
