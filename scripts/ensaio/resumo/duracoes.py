def duracoes(cortes):
    resultado = []
    for posicao, (inicio, fim) in enumerate(cortes):
        if fim < inicio:
            raise ValueError(
                f"corte {posicao} com fim antes do início: ({inicio!r}, {fim!r})"
            )
        resultado.append(fim - inicio)
    return resultado
