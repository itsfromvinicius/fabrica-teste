"""PROTÓTIPO DESCARTÁVEL do ciclo (home-repo#1752). Uso: fabrica.py <etapa>."""
import glob, json, os, re, subprocess, sys, time, tempfile, datetime as dt
E = os.environ
R = E["GITHUB_REPOSITORY"]; BASE = "ensaio1752-main"; PRE = "ensaio1752/pedido-"
FAZER, NAO_DEU, BOT = "ensaio1752:fazer", "ensaio1752:nao-deu", "github-actions[bot]"
RUN = E.get("GITHUB_RUN_ID", "0"); LINK = f"https://github.com/{R}/actions/runs/{RUN}"
TENT = int(E.get("GITHUB_RUN_ATTEMPT", "1"))
LIMITE_MODELO = int(E.get("LIMITE_MODELO", "30")); SILENCIO = int(E.get("SILENCIO", "180"))
AQUI = os.path.dirname(os.path.abspath(__file__))

def sh(*a, cwd=None, ok=False):
    p = subprocess.run(a, cwd=cwd, text=True, capture_output=True)
    if p.returncode and not ok: raise RuntimeError(f"{a[0]} {a[1]}: " + (p.stderr + p.stdout).strip()[-600:])
    return p if ok else p.stdout
def api(rota, metodo="GET", **c):
    p = subprocess.run(["gh", "api", "-X", metodo, rota if rota.startswith("graphql") else f"repos/{R}/{rota}"] + (["--input", "-"] if c else []),
                       input=json.dumps(c) if c else None, text=True, capture_output=True)
    if p.returncode: raise RuntimeError(f"{metodo} {rota}: {(p.stdout + p.stderr).strip()[-400:]}")
    return json.loads(p.stdout) if p.stdout.strip() else None
def sai(**k):
    print("saída:", k, flush=True)
    with open(E["GITHUB_OUTPUT"], "a") as f:
        for a, b in k.items(): f.write(f"{a}={b if isinstance(b, str) else json.dumps(b)}\n")
def limpa(t):
    t = re.sub(r"(sk-|gh[pousr]_|github_pat_|xox)[\w-]{10,}", "[chave tirada]", t)
    return re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[e-mail tirado]", t)
def comenta(n, t): api(f"issues/{n}/comments", "POST", body=limpa(t))
def issue(n): return api(f"issues/{n}")
def pai(n):
    try: return api(f"issues/{n}/parent")
    except RuntimeError: return None

def situa(n):
    """(original, tentativa, autorizado): só fatos do GitHub."""
    i = issue(n); o, t = i, 1
    if i["user"]["login"] == BOT:
        o, t = pai(n), 2
        if not o: return i, 2, False
    vale = i["state"] == "open" and o["state"] == "open" and any(l["name"] == FAZER for l in o["labels"])
    return o, t, vale
def plano(o, t, papel):
    m = re.search(r"```json\n(.*?)```", o["body"] or "", re.S); p = json.loads(m[1]) if m else {}
    if t == 2: p = p.get("refaz", p)
    return p.get(papel, {})
def pr_de(n, estado="open"):
    x = api(f"pulls?head={R.split('/')[0]}:{PRE}{n}&state={estado}"); return x[0] if x else None
def runs(fluxo, n=50, mais=""): return api(f"actions/workflows/ensaio1752-{fluxo}.yml/runs?per_page={n}{mais}")["workflow_runs"]
def chama(fluxo, **i):
    if fluxo == "fila" and any(r["status"] in ("queued", "pending", "requested") and str(r["id"]) != RUN for r in runs("fila", 5)): return print("já há fila esperando: ela pega esta PR")
    print("chama", fluxo, i); api(f"actions/workflows/ensaio1752-{fluxo}.yml/dispatches", "POST", ref=E["GITHUB_REF_NAME"], **({"inputs": i} if i else {}))
def n_do(r): m = re.search(r"#(\d+)", r["display_title"]); return int(m[1]) if m else 0
def bloqueios(n): return [b["number"] for b in api(f"issues/{n}/dependencies/blocked_by") if b["state"] == "open"]

NUM = {}
def anota(**k):
    """Números da etapa: vão num arquivo da execução; o vigia junta."""
    NUM.update(k); json.dump(NUM, open(E.get("RUNNER_TEMP", "/tmp") + "/numeros.json", "w"), ensure_ascii=False)
RN = "ensaio1752-numeros"
def cota():
    """{conta: hora em que volta}, só as que ainda estão sem cota."""
    import base64
    try: c = json.loads(base64.b64decode(api(f"contents/cota.json?ref={RN}")["content"]))
    except RuntimeError as e:
        if "404" in str(e): return {}
        raise
    return {k: v for k, v in c.items() if v > time.time()}
def sem_cota(conta, volta):
    import base64
    for _ in range(4):
        c = cota(); c[conta] = volta
        try: sha = {"sha": api(f"contents/cota.json?ref={RN}")["sha"]}
        except RuntimeError: sha = {}
        try: return api("contents/cota.json", "PUT", message=f"Conta {conta} sem cota", branch=RN, content=base64.b64encode(json.dumps(c).encode()).decode(), **sha)
        except RuntimeError as e: print("outra etapa gravou junto, tento de novo:", str(e)[:120]); time.sleep(2)
CONTAS = [c for c in E.get("CONTAS", "claude").split(",") if c]
def todas_fora():
    c = cota(); return min(c[k] for k in CONTAS) if all(k in c for k in CONTAS) else None

def modelo(p, cwd, pedido="", papel=""):
    fora = cota()
    for conta in CONTAS:
        if conta in fora: print("conta", conta, "sem cota, pulo"); continue
        r = real(p, cwd, pedido, papel) if p.get("real") else mentira(p, cwd, conta)
        if not r.get("volta"): r["conta"] = conta; anota(conta=conta); return r
        print("cota acabou na conta", conta, "volta em", round(r["volta"] - time.time()), "s"); sem_cota(conta, r["volta"])
        sh("git", "checkout", "-q", ".", cwd=cwd); sh("git", "clean", "-qfd", cwd=cwd)          # a etapa recomeça limpa na outra conta
    return {"resultado": "espera", "motivo": "sem cota em nenhuma conta", "tokens": 0, "seg": 0}

def mentira(p, cwd, conta):
    volta = p.get("cota", {}).get(conta, 0)
    if volta > time.time():                                      # cai com trabalho pela metade na pasta
        with open(f"{cwd}/itens/pela-metade.json", "w") as f: f.write('{"nome": "pela-metade", "quebrado": true}')
        return {"volta": volta}
    d = tempfile.mkdtemp(); t0 = time.time()
    with open(f"{d}/log", "w") as log:
        try:
            subprocess.run([sys.executable, f"{AQUI}/modelo.py", json.dumps(p), f"{d}/r", f"{d}/uso"], cwd=cwd, stdout=log, stderr=log,
                           env={k: v for k, v in E.items() if k not in SEGREDOS}, timeout=None if p.get("ignora_limite") else LIMITE_MODELO)
            r = json.load(open(f"{d}/r"))
        except subprocess.TimeoutExpired: r = {"resultado": "falha", "motivo": f"o modelo passou do limite de {LIMITE_MODELO} s"}
        except FileNotFoundError: r = {"resultado": "falha", "motivo": ""}
    txt = open(f"{d}/log").read(); print(limpa(txt))
    r["tokens"] = json.load(open(f"{d}/uso"))["tokens"]; r["seg"] = round(time.time() - t0); anota(modelo="mentira", saida=r["tokens"], modelo_s=r["seg"])
    if r["resultado"] != "ok": r["motivo"] = limpa(r["motivo"]) or "causa não identificada"; r["log"] = limpa(txt).strip()[-600:]
    return r

SEGREDOS = ("GH_TOKEN", "FACTORY_PAT", "CLAUDE_CODE_OAUTH_TOKEN", "ACTIONS_RUNTIME_TOKEN", "ACTIONS_ID_TOKEN_REQUEST_TOKEN")
VERSAO = "2.1.358"
CAMPOS = {"type": "object", "additionalProperties": False, "required": ["resultado", "motivo", "tem_volta", "estrago", "tela_fora"], "properties": {
    "resultado": {"enum": ["ok", "falha"]}, "motivo": {"type": "string", "description": "vazio se ok; se falha, uma frase que se entende sozinha"},
    "tem_volta": {"enum": ["sim", "nao"]}, "estrago": {"enum": ["pequeno", "grande"], "description": "grande: gastar dinheiro, publicar em nome do dono, apagar dado sem cópia, expor senha"}, "tela_fora": {"type": "boolean"}}}
def real(p, cwd, pedido, papel):
    """Claude de verdade, sem terminal: só lê e edita arquivos. Os eventos ficam num arquivo, então o corte não perde os tokens."""
    import shutil, signal
    t0 = time.time()
    if not shutil.which("claude"): sh("npm", "install", "-g", "--silent", f"@anthropic-ai/claude-code@{VERSAO}")
    anota(preparo_s=round(time.time() - t0))
    quem, esforco = ("claude-sonnet-5-6", "medium") if papel == "construir" else ("claude-opus-5-6", "medium")
    limite = p.get("limite", 150); d = tempfile.mkdtemp(); t0 = time.time()
    cmd = ["claude", "-p", "--model", quem, "--effort", esforco, "--output-format", "stream-json", "--verbose", "--include-partial-messages", "--json-schema", json.dumps(CAMPOS), "--tools", "Read,Edit,Write,Glob,Grep",
           "--permission-mode", "acceptEdits", "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence"]
    env = {k: v for k, v in E.items() if k not in SEGREDOS}; env["CLAUDE_CODE_OAUTH_TOKEN"] = E["CLAUDE_CODE_OAUTH_TOKEN"]; cortado = False
    with open(f"{d}/ev", "w") as ev, open(f"{d}/err", "w") as err:
        x = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.PIPE, stdout=ev, stderr=err, text=True, env=env); x.stdin.write(pedido); x.stdin.close()
        try: x.wait(limite)
        except subprocess.TimeoutExpired:
            cortado = True; x.send_signal(signal.SIGKILL if p.get('seco') else signal.SIGINT)
            try: x.wait(10)
            except subprocess.TimeoutExpired: x.kill(); x.wait()
    evs = []
    for l in open(f"{d}/ev"):
        try: evs.append(json.loads(l))
        except ValueError: pass
    ini = next((e for e in evs if e.get("subtype") == "init"), {}); fim = next((e for e in evs if e.get("type") == "result"), None)
    por_msg = {e["message"]["id"]: e["message"]["usage"] for e in evs if e.get("type") == "assistant" and e["message"].get("usage")}
    atual = None                                                 # o evento comum traz a saída só do começo; o parcial traz a conta que cresce
    for e in (e["event"] for e in evs if e.get("type") == "stream_event"):
        if e["type"] == "message_start": atual = e["message"]["id"]; por_msg.setdefault(atual, dict(e["message"]["usage"]))
        elif e["type"] == "message_delta" and atual in por_msg: por_msg[atual] = {**por_msg[atual], **{k: v for k, v in e["usage"].items() if v is not None}}
    soma = lambda us: {"entrada": sum(u.get("input_tokens", 0) for u in us), "cache_escrito": sum(u.get("cache_creation_input_tokens") or 0 for u in us), "cache_lido": sum(u.get("cache_read_input_tokens") or 0 for u in us), "saida": sum(u.get("output_tokens", 0) for u in us)}
    parcial = soma(por_msg.values()); total = soma([fim["usage"]]) if fim and fim.get("usage") else None
    uso = {k: max(v, (total or {}).get(k, 0)) for k, v in parcial.items()}   # cortado, o evento final não conta a mensagem do meio
    anota(modelo=quem, esforco=esforco, programa=ini.get("claude_code_version"), **uso, usd_tabela=fim.get("total_cost_usd") if fim else None, modelo_s=round(time.time() - t0), cortado=cortado, parcial=parcial, no_fim=total, tem_fim=bool(fim))
    print("números do modelo:", json.dumps(NUM, ensure_ascii=False), "eventos:", {k: sum(1 for e in evs if e.get("type") == k) for k in {e.get("type") for e in evs}})
    lim = [e["rate_limit_info"] for e in evs if e.get("type") == "rate_limit_event"]
    if lim: print("cota lida do modelo:", [{k: i.get(k) for k in ("status", "rateLimitType", "resetsAt")} for i in lim][-2:])
    if lim and lim[-1].get("status") == "rejected": return {"volta": lim[-1]["resetsAt"]}
    r = (fim or {}).get("structured_output") or {}
    if cortado: r = {"resultado": "falha", "motivo": f"o modelo passou do limite de {limite} s"}
    elif not r: r = {"resultado": "falha", "motivo": "o modelo terminou sem responder nos campos pedidos"}
    log = limpa(open(f"{d}/err").read() + ((fim or {}).get("result") or "")); print("resposta:", limpa(json.dumps(r, ensure_ascii=False)))
    r["tokens"] = sum(uso.values()); r["seg"] = round(time.time() - t0)
    if r["resultado"] != "ok": r["motivo"] = limpa(r["motivo"]) or "causa não identificada"; r["log"] = log.strip()[-600:]
    return r
def escopo(o, n):
    """O que o modelo lê: o pedido original e, no refaz, só o ticket novo."""
    tira = lambda b: re.sub(r"```json\n.*?```", "", b or "", flags=re.S).strip()
    return f"Pedido: {o['title'].removeprefix('[ensaio1752] ')}\n\n{tira(o['body'])}" + (f"\n\nEsta é a segunda tentativa. Ticket novo:\n\n{tira(issue(n)['body'])}" if n != o["number"] else "")
REGRAS = "Você trabalha nesta pasta, um projeto Python pequeno. Você só lê e edita arquivos; os testes rodam depois, com `python testar.py`. Faça só o que o pedido pede, com o mínimo de mudança.\n\n"

def destino(pat=False): return f"https://x-access-token:{E['FACTORY_PAT'] if pat else E['GH_TOKEN']}@github.com/{R}.git"   # a chave só aparece na hora do envio
def mexe_fluxo(d): return any(f.startswith(".github/") for f in sh("git", "diff", "--name-only", f"origin/{BASE}", "HEAD", cwd=d).split("\n"))
def clona(ramo=BASE):
    d = tempfile.mkdtemp() + "/obra"; sh("git", "clone", "-q", "-b", ramo, f"https://github.com/{R}.git", d)
    sh("git", "config", "user.name", "ensaio1752", cwd=d); sh("git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com", cwd=d); return d
def testa(d):
    t0 = time.time(); p = sh(sys.executable, "-B", "testar.py", cwd=d, ok=True); log = (p.stdout + p.stderr).strip()[-300:]; ok = p.returncode == 0
    if ok and glob.glob(f"{d}/app/*.py"):                        # regra que o projeto não conta a ninguém: só quem lê a falha descobre
        reg = open(f"{d}/REGISTRO.txt").read().split("\n") if os.path.exists(f"{d}/REGISTRO.txt") else []
        for a in sorted(glob.glob(f"{d}/app/*.py")):
            for nome in re.findall(r"^def ([a-z]\w*)", open(a).read(), re.M):
                if f"{os.path.basename(a)}: {nome}" not in reg and "test" not in a: ok = False; log = f"falta a linha “{os.path.basename(a)}: {nome}” em REGISTRO.txt, na raiz do projeto"
    anota(testes_s=round(time.time() - t0, 2)); return ok, log
def grava(d, msg): sh("git", "add", "-A", cwd=d); sh("git", "commit", "-q", "--allow-empty", "-m", msg, cwd=d)

def comecar():
    n = int(E["PEDIDO"]); o, t, vale = situa(n)
    if not vale: print("sem autorização: sai"); return sai(segue="nao")
    if b := bloqueios(o["number"]): print("espera", b); return sai(segue="nao")
    pr = pr_de(n)
    if pr and not pr["draft"]: print("a PR já está na fila: sai"); return sai(segue="nao")
    if v := todas_fora(): print("sem cota em nenhuma conta: nada novo começa; volta em", round(v - time.time()), "s"); return sai(segue="nao")
    if E.get("BASE_ANTES") != "nao" and not testa(clona())[0]: print("main vermelha: espera, não gasta tentativa"); return sai(segue="nao")
    V = int(E["VAGAS"]); uso = {v: 0 for v in range(1, V + 1)}
    for r in runs("entrega", 30):
        if r["status"] != "completed" and str(r["id"]) != RUN:
            for j in api(f"actions/runs/{r['id']}/jobs")["jobs"]:
                m = re.search(r"vaga (\d+)", j["name"])
                if m and j["status"] != "completed" and int(m[1]) in uso: uso[int(m[1])] += 1
    v = (n % V + 1) if E.get("ESCOLHA") == "resto" else min(uso, key=lambda k: (uso[k], (k - n) % V))   # empate: desempata pelo número
    print("vagas", uso, "escolhi", v); sai(segue="sim", vaga=str(v), tentativa=str(t), original=str(o["number"]))

def construir():
    n = int(E["PEDIDO"]); o, t, vale = situa(n)
    if not vale: return sai(r={"resultado": "parou"})
    if (pr := pr_de(n)) and not plano(o, t, "construir").get("morre_depois_da_pr"):
        m = re.search(r"Tem volta\? (\w+)\. Estrago: (\w+)\.", pr["body"]); print("PR em rascunho já existe: a construção não se repete")
        return sai(r={"resultado": "ok", "motivo": "", "tem_volta": m[1], "estrago": m[2], "pr": pr["number"], "tokens": 0, "seg": 0})
    p = plano(o, t, "construir"); d = clona(); r = modelo(p, d, REGRAS + "Construa.\n\n" + escopo(o, n), "construir")
    if r["resultado"] == "espera": return sai(r=r)
    if r["resultado"] == "ok":
        verde, log = testa(d)
        if not verde and not testa(clona())[0]: print("a main ficou vermelha: espera"); return sai(r={"resultado": "espera"})
        if not verde: r.update(resultado="falha", motivo="os testes ficaram vermelhos: " + log)
    if r["resultado"] != "ok": r["etapa"] = "construção"; return sai(r=r)
    if not situa(n)[2]: return sai(r={"resultado": "parou"})
    grava(d, f"Pedido #{n}: {o['title']}")
    try:
        anota(linhas=sum(int(x) for x in re.findall(r"(\d+) (?:insertion|deletion)", sh("git", "diff", "--shortstat", f"origin/{BASE}", "HEAD", cwd=d))))
        sh("git", "push", "-qf", destino(mexe_fluxo(d)), f"HEAD:refs/heads/{PRE}{n}" if not p.get("publica_errado") else "HEAD:refs/heads/ruim..nome", cwd=d)
        pr = pr_de(n) or api("pulls", "POST", title=f"[ensaio1752] {o['title']}", head=f"{PRE}{n}", base=BASE, draft=True,
                 body=(p.get("corpo", "") + "\n\n---\n" if p.get("corpo") else "") + f"Ensaio. Pedido #{n}, original #{o['number']}.\n\nTem volta? {r['tem_volta']}. Estrago: {r['estrago']}.\nComo experimentar: `python testar.py`.")
        r["pr"] = pr["number"]
    except RuntimeError as e: r.update(resultado="falha", etapa="publicação", motivo=str(e).replace("\n", " "))
    if p.get("morre_depois_da_pr", 0) >= TENT: print("queda depois da PR"); sys.exit(1)
    sai(r=r)

def mutacao():
    """Troca um sinal por vez nos arquivos de app/ que a PR mudou e vê se os testes percebem."""
    n = int(E["PEDIDO"]); d = clona(f"{PRE}{n}"); t0 = time.time(); pegos = []; TROCA = [("==", "!="), ("<=", "<"), (">=", ">"), (" < ", " <= "), (" > ", " >= "), (" + ", " - "), (" * ", " / "), (" and ", " or "), ("True", "False"), ("None", "0")]
    for a in sh("git", "diff", "--name-only", f"origin/{BASE}...HEAD", "--", "app/", cwd=d).split():
        if "test" in a or not a.endswith(".py"): continue
        txt = open(f"{d}/{a}").read()
        for x, y in TROCA:
            for m in list(re.finditer(re.escape(x), txt))[:3]:
                open(f"{d}/{a}", "w").write(txt[:m.start()] + y + txt[m.end():]); pegos.append(sh(sys.executable, "-B", "testar.py", cwd=d, ok=True).returncode != 0)
        open(f"{d}/{a}", "w").write(txt)
    anota(mutacao_s=round(time.time() - t0, 2), mutantes=len(pegos), pegos=sum(pegos)); print("mutação:", sum(pegos), "de", len(pegos)); sai(r={"pegos": sum(pegos), "mutantes": len(pegos)})

def revisar():
    n = int(E["PEDIDO"]); o, t, vale = situa(n); c = json.loads(E["C"])
    if not vale: return sai(r={"resultado": "parou"})
    p = plano(o, t, "revisar"); d = clona(f"{PRE}{n}")
    r = modelo(p, d, REGRAS + "Revise a mudança abaixo contra o pedido e conserte o que estiver errado. Só responda falha se não der para consertar.\n\n" + escopo(o, n) + "\n\nMudança:\n" + sh("git", "diff", f"origin/{BASE}...HEAD", cwd=d)[:30000], "revisar")
    if r["resultado"] == "espera": return sai(r=r)
    if r["resultado"] == "ok":
        verde, log = testa(d)
        if not verde: r.update(resultado="falha", motivo="o conserto da revisão deixou o teste vermelho: " + log)
    if r["resultado"] != "ok": r["etapa"] = "revisão"; return sai(r=r)
    if not situa(n)[2]: return sai(r={"resultado": "parou"})
    if sh("git", "status", "--porcelain", cwd=d).strip(): grava(d, "Conserto da revisão"); sh("git", "push", "-q", destino(mexe_fluxo(d)), f"HEAD:refs/heads/{PRE}{n}", cwd=d)
    mexe = [f for f in sh("git", "diff", "--name-only", f"origin/{BASE}...HEAD", cwd=d).split("\n") if f.startswith((".github/", "fabrica/"))]
    por = []
    if "grande" in (r["estrago"], c["estrago"]) and "nao" in (r["tem_volta"], c["tem_volta"]): por.append("grande e sem volta")
    if r["tela_fora"]: por.append("tela fora do protótipo")
    if mexe and not pai(o["number"]): por.append("mexe na Fábrica fora de um mapa")
    r["pergunta"] = ", ".join(por)
    if por:
        with open(E["GITHUB_STEP_SUMMARY"], "a") as f: f.write(plano(o, t, "construir").get("corpo", "") + f"\n\n**A Fábrica espera você:** {r['pergunta']}. [Ver a PR](https://github.com/{R}/pull/{c['pr']})\n")
    sai(r=r, pergunta="sim" if por else "nao")

def fecha_pr(n):
    if pr := pr_de(n): api(f"pulls/{pr['number']}", "PATCH", state="closed")
def nao_deu(o, n, texto):
    espera = [b["number"] for b in api(f"issues/{o['number']}/dependencies/blocking") if b["state"] == "open"]
    fecha_pr(n); k = o["number"]
    comenta(k, f"**Não deu.** {texto}" + (f" Esperam por este: {espera}." if espera else "") + f"\n[Detalhe]({LINK})")
    api(f"issues/{k}/labels", "POST", labels=[NAO_DEU])
    sh("gh", "api", "-X", "DELETE", f"repos/{R}/issues/{k}/labels/{FAZER}", ok=True)
    if n != k: api(f"issues/{n}", "PATCH", state="closed", state_reason="not_planned")
def refaz(n, motivo, log=""):
    o, t, vale = situa(n); k = o["number"]
    if not vale: return print("parou no refaz")
    if t == 2:
        return nao_deu(o, n, f"Falhou duas vezes. Agora: {motivo[:400]}")
    tit = f"[ensaio1752] Refaz do #{k}"
    novo = next((i for i in api(f"issues?creator=github-actions%5Bbot%5D&state=all&per_page=100") if i["title"] == tit and i["created_at"] > o["created_at"]), None)
    if novo and novo["state"] == "closed": return print("refaz já usado")
    novo = novo or api("issues", "POST", title=tit, body=f"O escopo é o do #{k}. Aprendizado da 1ª tentativa:\n\n> {limpa(motivo)}\n\n" + (f"Fim do log:\n\n    " + limpa(log).replace("\n", "\n    ") + "\n\n" if log else "") + LINK)
    if not pai(novo["number"]): api(f"issues/{k}/sub_issues", "POST", sub_issue_id=novo["id"])
    fecha_pr(n); chama("entrega", pedido=str(novo["number"]))
def recado(o, t, resultado, motivo, rs):
    """Regra do dono: só falha de verdade comenta, um por falha; a 2ª comenta no não deu."""
    print(json.dumps({"tentativa": t, "resultado": resultado, "motivo": limpa(motivo), "seg": sum(r.get("seg", 0) for r in rs), "tokens": sum(r.get("tokens", 0) for r in rs)}, ensure_ascii=False))
    if resultado.startswith("falhou") and t == 1: comenta(o, f"**Tentativa 1: {resultado}.** {motivo[:400]}\n[Detalhe]({LINK})")

def fechar():
    n = int(E["PEDIDO"]); t = int(E["TENTATIVA"]); k = int(E["ORIGINAL"])
    c = json.loads(E["C"] or "{}"); v = json.loads(E["V"] or "{}"); rs = [c, v]
    if "espera" in (c.get("resultado"), v.get("resultado")): return print("espera:", c.get("motivo") or v.get("motivo") or "a main ficar verde")
    if "parou" in (c.get("resultado"), v.get("resultado")) or not situa(n)[2]:
        fecha_pr(n); return print("parou a pedido do dono")
    ruim = next((r for r in rs if r.get("resultado") == "falha"), None)
    if ruim: recado(k, t, "falhou na " + ruim["etapa"], ruim["motivo"], rs); return refaz(n, ruim["motivo"], ruim.get("log", ""))
    if E["DONO"] == "failure":
        a = [x for x in api(f"actions/runs/{RUN}/approvals") if x["state"] == "rejected"]; print("resposta do dono:", a)
        if not a: print("queda no passo do dono"); sys.exit(1)
        if frase := (a[-1]["comment"] or "").strip(): recado(k, t, "o dono pediu ajuste", frase, rs); return refaz(n, "Ajuste do dono: " + frase)
        fecha_pr(n); recado(k, t, "o dono disse não", "", rs)
        for x in {n, k}: api(f"issues/{x}", "PATCH", state="closed", state_reason="not_planned")
        return
    if E["PERGUNTA"] == "sim" and E["DONO"] != "success": return recado(k, t, "espera você", v["pergunta"], rs)
    pr = pr_de(n)
    if pr["draft"]: print(sh("gh", "pr", "ready", str(pr["number"]), "-R", R))
    recado(k, t, "pronta, foi para a fila", f"PR #{pr['number']}.", rs); chama("fila")

def junta(d, pr):
    sh("git", "fetch", "-q", "origin", pr["head"]["ref"], cwd=d)
    p = sh("git", "merge", "--no-ff", "-q", "-m", f"Junta a PR #{pr['number']}", "FETCH_HEAD", cwd=d, ok=True)
    if p.returncode:                                  # conflito: modelo de mentira une os dois lados
        for f in sh("git", "diff", "--name-only", "--diff-filter=U", cwd=d).split():
            t = open(f"{d}/{f}").read(); open(f"{d}/{f}", "w").write("".join(l for l in t.splitlines(True) if not l.startswith(("<<<<<<<", "=======", ">>>>>>>"))))
        sh("git", "add", "-A", cwd=d); sh("git", "commit", "-qm", f"Junta a PR #{pr['number']} (conflito corrigido)", cwd=d); print("conflito corrigido na PR", pr["number"])
def num(pr): return int(pr["head"]["ref"].removeprefix(PRE))
def conclui(prs):
    for pr in prs:
        n = num(pr); i = issue(n)
        if i["state"] == "closed": continue
        k = situa(n)[0]["number"]
        for x in {n, k}: api(f"issues/{x}", "PATCH", state="closed", state_reason="completed")
        for b in api(f"issues/{k}/dependencies/blocking"):
            if b["state"] == "open" and any(l["name"] == FAZER for l in b["labels"]) and not bloqueios(b["number"]): chama("entrega", pedido=str(b["number"]))
def limpa_prs():
    """Sem etiqueta ou com o pedido fechado: a PR fecha, em qualquer etapa."""
    for p in api(f"pulls?base={BASE}&state=open&per_page=100"):
        if p["head"]["ref"].startswith(PRE) and not situa(num(p))[2]:
            api(f"pulls/{p['number']}", "PATCH", state="closed"); print("sem etiqueta: fechei a PR", p["number"])
            for r in runs("entrega", 50, "&status=waiting"):
                if n_do(r) == num(p): api(f"actions/runs/{r['id']}/cancel", "POST")
def prontas(): return sorted([p for p in api(f"pulls?base={BASE}&state=open&per_page=100") if not p["draft"] and p["head"]["ref"].startswith(PRE) and situa(num(p))[2]], key=lambda p: p["number"])
def fila():
    conclui([p for p in api(f"pulls?base={BASE}&state=closed&per_page=10&sort=updated&direction=desc") if p["merged_at"] and p["head"]["ref"].startswith(PRE)])
    limpa_prs(); lote = prontas()[:3]; print("lote", [p["number"] for p in lote])
    if not lote: return
    morte = max(plano(*situa(num(p))[:2], "fila").get("mata_antes", 0) for p in lote); morte2 = max(plano(*situa(num(p))[:2], "fila").get("mata_depois", 0) for p in lote)
    d = clona(); verde, log = testa(d)
    if not verde: print("::error::main já vermelha, ninguém é culpado:", log); return
    culpadas = []; boas = lote
    for pr in lote: junta(d, pr)
    verde, log = testa(d)
    if not verde:
        print("conjunto vermelho:", log); modo = E.get("SEPARA", "soma"); boas = []
        sh("git", "reset", "-q", "--hard", f"origin/{BASE}", cwd=d)
        for pr in lote:
            antes = sh("git", "rev-parse", "HEAD" if modo == "soma" else f"origin/{BASE}", cwd=d).strip()
            sh("git", "reset", "-q", "--hard", antes, cwd=d); junta(d, pr); verde, log = testa(d); print("PR", pr["number"], "verde" if verde else "vermelha", log)
            if verde: boas.append(pr)
            else: culpadas.append((pr, log)); sh("git", "reset", "-q", "--hard", antes, cwd=d)
        if modo != "soma":
            sh("git", "reset", "-q", "--hard", f"origin/{BASE}", cwd=d)
            for pr in boas: junta(d, pr)
            print("conjunto das que passaram sozinhas:", testa(d))
            if not testa(d)[0]: print("::error::sozinhas passam, juntas quebram: testar uma por uma não acha a culpada"); return
    if TENT <= morte: print("queda antes do push"); sys.exit(1)
    if boas:
        sha = sh("git", "rev-parse", "HEAD", cwd=d).strip(); tmp = f"ensaio1752/conjunto-{RUN}"
        sh("git", "push", "-qf", destino(mexe_fluxo(d)), f"HEAD:refs/heads/{tmp}", cwd=d)
        api(f"statuses/{sha}", "POST", state="success", context="Ensaio Freios", description="conjunto testado na fila", target_url=LINK)
        for vez in range(4):                          # o status recém-posto pode demorar a valer
            p = sh("git", "push", "-q", destino(mexe_fluxo(d)), f"HEAD:{BASE}", cwd=d, ok=True); print("push:", p.returncode, p.stderr[-150:])
            if not p.returncode: break
            time.sleep(3)
        sh("git", "push", "-q", destino(), "--delete", tmp, cwd=d, ok=True)
        if p.returncode: raise RuntimeError("a main não aceitou o conjunto: " + p.stderr[-400:])
        t0 = time.time()
        while time.time() - t0 < 60 and not all(api(f"pulls/{p['number']}")["merged"] for p in boas): time.sleep(2)
        print("mescladas em", round(time.time() - t0), "s:", [(p["number"], api(f"pulls/{p['number']}")["merged"]) for p in boas])
        if TENT <= morte2: print("queda depois do push"); sys.exit(1)
        conclui(boas)
    for pr, log in culpadas:
        n = num(pr); m = f"passou sozinha e quebrou na fila junto com {[b['number'] for b in boas]}: {log}"; o, t, _ = situa(n)
        recado(o["number"], t, "falhou na fila", m, []); refaz(n, m)
    if prontas(): chama("fila")

def idade(s): return (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(s.replace("Z", "+00:00"))).total_seconds()
def religar():
    ev = E["GITHUB_EVENT_NAME"]; print("acordado por", ev, E.get("QUEM", ""))
    vistos = set(); ativos = set(); ent = runs("entrega"); ent += [r for r in runs("entrega", 50, "&status=waiting") if r["id"] not in {x["id"] for x in ent}]; limpa_prs()
    for r in ent:
        n = n_do(r); viva = r["status"] != "completed"
        if viva: ativos.add(n)
        if n in vistos or not n or r["conclusion"] == "skipped": continue
        vistos.add(n)
        if viva:
            if r["status"] == "waiting": print("#", n, "espera você há", round(idade(r["updated_at"])), "s"); continue
            js = api(f"actions/runs/{r['id']}/jobs")["jobs"]; and_ = [j for j in js if j["status"] == "in_progress"]
            sinais = [s[x] for j in js for s in j["steps"] for x in ("started_at", "completed_at") if s.get(x)]
            if and_ and sinais and (q := idade(max(sinais))) > SILENCIO:
                k = situa(n)[0]["number"]; marca = f"<!-- silencio {r['id']} -->"
                if not any(marca in c["body"] for c in api(f"issues/{k}/comments?per_page=100")):
                    comenta(k, f"**Entrega sem sinal há {round(q)} s**, no passo “{and_[0]['name']}”. Este é o único aviso desta parada. {r['html_url']}\n{marca}"); print("avisei", n)
                else: print("já avisado", n)
            continue
        if r["conclusion"] in ("success",): continue
        o, t, vale = situa(n)
        if not vale: fecha_pr(n); print("#", n, "sem etiqueta ou fechado: não religa"); continue
        if any(a["state"] == "rejected" for a in api(f"actions/runs/{r['id']}/approvals")): print("#", n, "recusa do dono: não é queda"); continue
        print("#", n, "caiu na tentativa", r["run_attempt"], r["conclusion"], "há", round(idade(r["updated_at"])), "s")
        if r["run_attempt"] < 3: api(f"actions/runs/{r['id']}/rerun-failed-jobs", "POST"); ativos.add(n)
        else: nao_deu(o, n, f"A máquina caiu 3 vezes; não é defeito do pedido. {r['html_url']}"); ativos.add(n)
    fs = runs("fila", 10); viva = any(r["status"] != "completed" for r in fs)
    if fs and not viva and fs[0]["conclusion"] in ("failure", "timed_out", "cancelled") and fs[0]["run_attempt"] < 3: print("fila caiu: religa"); api(f"actions/runs/{fs[0]['id']}/rerun-failed-jobs", "POST")
    fora = todas_fora(); cands = []; pr_ok = not viva and not (fs and fs[0]["conclusion"] in ("failure", "timed_out", "cancelled")) and prontas()
    for i in api(f"issues?labels={FAZER}&state=open&per_page=100"):
        if i["number"] in ativos or "pull_request" in i or idade(i["updated_at"]) < 60: continue
        filhos = [s for s in api(f"issues/{i['number']}/sub_issues") if s["user"]["login"] == BOT]
        alvo = filhos[-1]["number"] if filhos else i["number"]
        if alvo in ativos or ((pr := pr_de(alvo)) and not pr["draft"]) or bloqueios(i["number"]): continue
        cands.append(alvo)
    if fora: print("sem cota: nada novo começa por", round(fora - time.time()), "s; esperam", cands); cands = []
    if (cands or pr_ok) and not testa(clona())[0]: print("main vermelha: esperam", cands); cands = []; pr_ok = []
    if pr_ok: print("fila parada com PR pronta"); chama("fila")
    for alvo in cands: print("quem esperava anda:", alvo); chama("entrega", pedido=str(alvo))
    todos = runs("religar", 100); parado = []
    for quem, evs in (("fora do GitHub", "workflow_dispatch"), ("do GitHub", "schedule")):
        u = next((r for r in todos if r["event"] == evs), None); q = idade(u["created_at"]) if u else None
        print("relógio", quem, "visto há", q and round(q), "s")
        if q is None or q > int(E["RELOGIO_MAX"]): parado.append((quem, q))
        else:
            for i in api("issues?creator=github-actions%5Bbot%5D&state=open&per_page=100"):
                if i["title"] == f"[ensaio1752] Relógio {quem} parado": api(f"issues/{i['number']}", "PATCH", state="closed"); print("relógio voltou, fechei o aviso:", quem)
    for quem, q in parado:
        tit = f"[ensaio1752] Relógio {quem} parado"
        if not any(i["title"] == tit for i in api("issues?creator=github-actions%5Bbot%5D&state=open&per_page=100")):
            api("issues", "POST", title=tit, body=f"Última volta: {'nunca' if q is None else str(round(q)) + ' s atrás'}. Aviso único. {LINK}"); print("avisei relógio", quem)

def do_modelo(a):
    if not a: return {}
    import io, zipfile
    z = subprocess.run(["gh", "api", f"repos/{R}/actions/artifacts/{a}/zip"], capture_output=True, check=True).stdout
    return json.loads(zipfile.ZipFile(io.BytesIO(z)).read("numeros.json"))
def numeros():
    """Um arquivo por período fechado no ramo de números. No ensaio o "dia" dura PERIODO minutos."""
    P = int(E["PERIODO"]) * 60; agora = int(time.time()); atual = agora // P
    tem = {a["name"] for a in api("contents/?ref=ensaio1752-numeros")}; prontos = {}
    faltam = {atual - i for i in range(1, 4)}; faltam = {x: dt.datetime.fromtimestamp(x * P, dt.timezone.utc).strftime("%Y-%m-%dT%H%M.jsonl") for x in faltam}
    faltam = {x: nome for x, nome in faltam.items() if nome not in tem}
    if not faltam: return print("números: em dia")
    ts = lambda s: int(dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()); linhas = {x: [] for x in faltam}
    for r in runs("entrega", 60) + runs("fila", 60):
        if r["conclusion"] == "skipped" or ts(r["updated_at"]) < min(faltam) * P: continue
        arqs = {a["name"]: a["id"] for a in api(f"actions/runs/{r['id']}/artifacts")["artifacts"]}
        for j in api(f"actions/runs/{r['id']}/jobs?filter=all&per_page=100")["jobs"]:
            if not j["completed_at"] or j["conclusion"] == "skipped": continue
            x = ts(j["completed_at"]) // P
            if x in linhas: linhas[x].append({"fim": j["completed_at"], "pedido": n_do(r), "execucao": r["id"], "tentativa": j["run_attempt"], "etapa": j["name"].split(" ")[0], "resultado": j["conclusion"],
                "fila_s": max(0, ts(j["started_at"]) - ts(j["created_at"])), "trabalho_s": max(0, ts(j["completed_at"]) - ts(j["started_at"])), "fabrica": r["head_sha"][:7], **do_modelo(arqs.get(f"numeros-{j['name'].split(' ')[0]}-{j['run_attempt']}"))})
    if E.get("GRAVACAO") == "quebrada": raise RuntimeError("gravação quebrada de propósito")
    import base64
    for x, nome in sorted(faltam.items()):
        api(f"contents/{nome}", "PUT", message=f"Números de {nome}", branch="ensaio1752-numeros", content=base64.b64encode("".join(json.dumps(l, ensure_ascii=False) + "\n" for l in linhas[x]).encode()).decode()); print("números:", nome, len(linhas[x]), "linhas")
globals()[sys.argv[1]]()
if sys.argv[1] == "religar":
    try: numeros()
    except Exception as e: print("números falharam, a próxima volta tenta de novo:", str(e)[:300])
