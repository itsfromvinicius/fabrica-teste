import re

_FORMATO = re.compile(r"[0-9]+(?::[0-9]{2}){1,2}", re.ASCII)


def segundos_do_relogio(texto):
    if not isinstance(texto, str) or not _FORMATO.fullmatch(texto):
        raise ValueError(f"relógio inválido: {texto!r}")
    campos = [int(campo) for campo in texto.split(":")]
    if any(campo >= 60 for campo in campos[1:]):
        raise ValueError(f"minutos ou segundos fora de 0-59: {texto!r}")
    total = 0
    for campo in campos:
        total = total * 60 + campo
    return total
