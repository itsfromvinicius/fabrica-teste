import json


def em_minutos( segundos ):
    if segundos < 0:
        raise ValueError("a duração não pode ser negativa")
    return f'{segundos // 60}:{segundos % 60:02d}'
