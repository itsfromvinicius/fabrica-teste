import json
import os
import shutil
import sys
import tempfile


def nota_nova(nota):
    if isinstance(nota, str):
        return {"texto": nota}
    if isinstance(nota, dict) and isinstance(nota.get("texto"), str):
        return nota
    raise ValueError("nota fora dos dois formatos: %r" % (nota,))


def converter(caminho):
    with open(caminho, encoding="utf-8") as f:
        notas = json.load(f)
    if not isinstance(notas, list):
        raise ValueError("%s não é uma lista de notas" % caminho)
    novas = [nota_nova(n) for n in notas]
    pasta = os.path.dirname(os.path.abspath(caminho))
    fd, temporario = tempfile.mkstemp(dir=pasta, prefix=".notas-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(novas, f, ensure_ascii=False, indent=2)
            f.write("\n")
        shutil.copymode(caminho, temporario)
        os.replace(temporario, caminho)
    except BaseException:
        os.unlink(temporario)
        raise
    return novas


if __name__ == "__main__":
    converter(sys.argv[1] if len(sys.argv) > 1 else "dados-ensaio/notas.json")
