def em_relogio(segundos):
    if segundos < 0:
        raise ValueError("o tempo não pode ser negativo")
    minutos, resto = divmod(int(segundos), 60)
    return f"{minutos}:{resto:02d}"
