import json, os, subprocess, sys, statistics, time, pathlib
RAIZ = pathlib.Path(sys.argv[1]).resolve(); NOME = sys.argv[2]; B = pathlib.Path(sys.argv[3]).resolve() / "node_modules/.bin"; AQUI = pathlib.Path("cfg").resolve(); AQUI.mkdir(exist_ok=True)
N = 7
def lista(*ext):
    s = subprocess.run(["git", "ls-files"], cwd=RAIZ, capture_output=True, text=True).stdout.split("\n")
    return [f for f in s if f.endswith(ext) and not f.endswith(".min.js") and "/dist/" not in f and (RAIZ / f).is_file() and not (RAIZ / f).is_symlink()]
def cfg(n, x):
    p = AQUI / n; p.parent.mkdir(exist_ok=True); p.write_text(json.dumps(x)); return str(p)
prettier = cfg("prettier.json", dict(singleQuote=True, printWidth=120))
biome = cfg("biome/biome.json", dict(files=dict(maxSize=9000000), formatter=dict(indentStyle="space", lineWidth=120), javascript=dict(formatter=dict(quoteStyle="single")), linter=dict(rules=dict(recommended=True))))
oxfmt = cfg("oxfmt.json", dict(singleQuote=True, printWidth=120))
oxlint = cfg("oxlint.json", dict(categories=dict(correctness="error")))
def medir(cmd, arqs, n=N):
    t = []
    for i in range(n + 1):
        a = time.perf_counter(); r = subprocess.run([*map(str, cmd), *arqs], cwd=RAIZ, capture_output=True, text=True); t.append(time.perf_counter() - a)
    return statistics.median(t[1:]), min(t[1:]), max(t[1:]), r
def linha(tipo, nome, cmd, arqs, meio):
    try:
        m, a, b, r = medir(cmd, arqs); u = medir(cmd, [meio])[0]
        print(f"| {NOME} | {tipo} | {nome} | {m:.3f} | {a:.3f} a {b:.3f} | {u:.3f} | rc {r.returncode} |", flush=True)
        if r.returncode not in (0, 1): print("    ERRO", (r.stderr or r.stdout)[:400].replace("\n", " "))
    except Exception as e: print("ERRO", nome, repr(e)[:300])
js, py = lista(".js", ".mjs", ".cjs", ".ts"), lista(".py")
mj = sorted(js, key=lambda f: (RAIZ / f).stat().st_size)[len(js) // 2]; mp = sorted(py, key=lambda f: (RAIZ / f).stat().st_size)[len(py) // 2]
print(f"## {NOME}: {len(js)} JS/TS, {len(py)} Python, {os.cpu_count()} processadores\n| repo | tipo | ferramenta | tudo (s, mediana) | menor a maior | 1 arquivo (s) | saída |\n|---|---|---|---|---|---|---|")
ig = "--ignore-path=/dev/null"
FJ = {"Prettier": ([B/"prettier", "--config", prettier, ig], "--check", "--write"), "Biome": ([B/"biome", "format", "--config-path", str(AQUI/"biome")], None, "--write"),
      "oxfmt": ([B/"oxfmt", "-c", oxfmt], "--check", "--write"), "deno fmt": ([B/"deno", "fmt", "--no-config", "--single-quote", "--line-width=120"], "--check", "")}
FP = {"ruff format": (["ruff", "format", "--no-cache"], "--check", ""), "Black": (["black", "-q", "-l", "140"], "--check", "")}
for n, (c, chk, _) in FJ.items(): linha("formatar JS", n, [*c, *([chk] if chk else [])], js, mj)
for n, (c, chk, _) in FP.items(): linha("formatar Python", n, [*c, chk], py, mp)
econf = RAIZ / ("scripts/freios/eslint.config.mjs" if NOME == "home-repo" else "scripts/regras/eslint.config.mjs")
linha("lint JS", "ESLint (regras de hoje)", [B/"eslint", "--config", econf, "--no-warn-ignored"], js, mj)
linha("lint JS", "Biome lint", [B/"biome", "lint", "--config-path", str(AQUI/"biome"), "--max-diagnostics=1"], js, mj)
linha("lint JS", "oxlint", [B/"oxlint", "-c", oxlint, "--quiet"], js, mj)
linha("lint Python", "ruff check", ["ruff", "check", "--no-cache", "-q"], py, mp)
print("\n### Quanto cada formatador mexeria")
git = lambda *a: subprocess.run(["git", *a], cwd=RAIZ, capture_output=True, text=True).stdout.strip()
for d, arqs in ((FJ, js), (FP, py)):
    for n, (c, _, w) in d.items():
        subprocess.run([*map(str, c), *([w] if w else []), *arqs], cwd=RAIZ, capture_output=True)
        acima = sum((RAIZ / f).stat().st_size > 20000 for f in arqs); dif = git("diff", "--shortstat"); git("checkout", "-q", ".")
        antes = sum((RAIZ / f).stat().st_size > 20000 for f in arqs)
        print(f"- {n}: {dif or 'nada'}; acima de 20.000 bytes: {antes} -> {acima}", flush=True)
