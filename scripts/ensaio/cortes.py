def duracao_media(cortes):
    duracoes = [fim - inicio + 1 for inicio, fim in cortes]
    return sum(duracoes) / len(duracoes)
