"""Teste do tronco do ensaio: cada item tem nome próprio, e os testes de app/ passam."""
import glob, json, sys, unittest
itens = [json.load(open(f)) for f in sorted(glob.glob("itens/*.json"))]
nomes = [i["nome"] for i in itens]; rep = sorted({n for n in nomes if nomes.count(n) > 1})
if rep: sys.exit(f"nome repetido: {rep}")
if any(i.get("quebrado") for i in itens): sys.exit("item marcado como quebrado")
r = unittest.TextTestRunner(verbosity=0).run(unittest.defaultTestLoader.discover("app", "test_*.py"))
if not r.wasSuccessful(): sys.exit("testes de app/ vermelhos")
print(len(itens), "itens,", r.testsRun, "testes, verde")
