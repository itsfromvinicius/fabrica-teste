CURTO_ATE_S = 60
MEDIO_ATE_S = 600


def faixa_de_duracao(segundos):
    if segundos is None:
        return "sem dado"
    if segundos < 0:
        raise ValueError(f"duração negativa: {segundos}")
    if segundos <= CURTO_ATE_S:
        return "curto"
    if segundos <= MEDIO_ATE_S:
        return "medio"
    return "longo"
