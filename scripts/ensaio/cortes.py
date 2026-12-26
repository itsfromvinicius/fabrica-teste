def duracao_media(cortes):
    if not cortes:
        return 0
    duracoes = [fim - inicio for inicio, fim in cortes]
    return sum(duracoes) / len(duracoes)
