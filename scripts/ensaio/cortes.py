def duracao_media(cortes):
    if not cortes:
        return 0
    for inicio, fim in cortes:
        if fim < inicio:
            raise ValueError(f"corte com fim antes do início: ({inicio}, {fim})")
    return sum(fim - inicio for inicio, fim in cortes) / len(cortes)
