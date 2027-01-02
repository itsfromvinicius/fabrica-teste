"""Teste do tronco do ensaio: cada item tem nome próprio."""
import glob, json, sys
itens = [json.load(open(f)) for f in sorted(glob.glob("itens/*.json"))]
nomes = [i["nome"] for i in itens]; rep = sorted({n for n in nomes if nomes.count(n) > 1})
if rep: sys.exit(f"nome repetido: {rep}")
if any(i.get("quebrado") for i in itens): sys.exit("item marcado como quebrado")
print(len(itens), "itens, verde")
