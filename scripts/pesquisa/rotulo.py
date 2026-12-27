from scripts.pesquisa.folha import formatar_views


def rotulo(titulo, views):
    return f"{titulo.strip()} ({formatar_views(views)})"
