def soma_horas(a, b):
    total = 0
    for tempo in (a, b):
        horas, minutos = tempo.split(":")
        total += int(horas) * 60 + int(minutos)
    horas, minutos = divmod(total, 60)
    return f"{horas:02d}:{minutos:02d}"
