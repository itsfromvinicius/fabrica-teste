"""Funções de texto do projeto."""


def iniciais(nome):
    """'ana maria' vira 'AM'."""
    return "".join(p[0].upper() for p in nome.split())
