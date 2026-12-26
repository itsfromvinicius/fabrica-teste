def recado_de_disco(livres_gb):
    verbo = "sobra" if livres_gb == 1 else "sobram"
    return f"O disco está cheio: {verbo} {livres_gb} GB."
