from scripts.video.observa import cota


def horas_ate(reset, agora):
    fim, inicio = cota.instante_utc(reset), cota.instante_utc(agora)
    if fim is None or inicio is None:
        return None
    return round(max((fim - inicio).total_seconds(), 0) / 3600, 1)
