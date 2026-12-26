def duracao_media(cortes):
    if not cortes:
        return 0
    duracoes = [fim - inicio for inicio, fim in cortes]
    if any(duracao < 0 for duracao in duracoes):
        raise ValueError("corte com fim antes do início")
    return sum(duracoes) / len(duracoes)
