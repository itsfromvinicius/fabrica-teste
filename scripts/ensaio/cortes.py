def duracao_media(cortes):
    duracoes = [fim - inicio for inicio, fim in cortes]
    return sum(duracoes) / len(duracoes)
