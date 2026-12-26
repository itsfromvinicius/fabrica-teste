def faixa_de_views(views):
    if views is None:
        return "sem dado"
    if views < 0:
        raise ValueError(f"views não pode ser negativo: {views}")
    if views < 1_000:
        return "pequeno"
    if views < 100_000:
        return "medio"
    return "grande"
