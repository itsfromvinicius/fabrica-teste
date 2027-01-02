"""PROTÓTIPO DESCARTÁVEL do ciclo (home-repo#1752). Uso: fabrica.py <etapa>."""
import json, os, re, subprocess, sys, time, tempfile, datetime as dt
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
def runs(fluxo, n=50): return api(f"actions/workflows/ensaio1752-{fluxo}.yml/runs?per_page={n}")["workflow_runs"]
def chama(fluxo, **i):
    if fluxo == "fila" and any(r["status"] in ("queued", "pending", "requested") and str(r["id"]) != RUN for r in runs("fila", 5)): return print("já há fila esperando: ela pega esta PR")
    print("chama", fluxo, i); api(f"actions/workflows/ensaio1752-{fluxo}.yml/dispatches", "POST", ref=E["GITHUB_REF_NAME"], **({"inputs": i} if i else {}))
def n_do(r): m = re.search(r"#(\d+)", r["display_title"]); return int(m[1]) if m else 0
def bloqueios(n): return [b["number"] for b in api(f"issues/{n}/dependencies/blocked_by") if b["state"] == "open"]

def modelo(p, cwd):
    d = tempfile.mkdtemp(); t0 = time.time()
    with open(f"{d}/log", "w") as log:
        try:
            subprocess.run([sys.executable, f"{AQUI}/modelo.py", json.dumps(p), f"{d}/r", f"{d}/uso"], cwd=cwd, stdout=log, stderr=log,
                           env={k: v for k, v in E.items() if k != "GH_TOKEN"}, timeout=None if p.get("ignora_limite") else LIMITE_MODELO)
            r = json.load(open(f"{d}/r"))
        except subprocess.TimeoutExpired: r = {"resultado": "falha", "motivo": f"o modelo passou do limite de {LIMITE_MODELO} s"}
        except FileNotFoundError: r = {"resultado": "falha", "motivo": ""}
    txt = open(f"{d}/log").read(); print(limpa(txt))
    r["tokens"] = json.load(open(f"{d}/uso"))["tokens"]; r["seg"] = round(time.time() - t0)
    if r["resultado"] != "ok": r["motivo"] = limpa(r["motivo"]) or "causa não identificada"; r["log"] = limpa(txt).strip()[-600:]
    return r
def clona(ramo=BASE):
    d = tempfile.mkdtemp() + "/obra"; sh("git", "clone", "-q", "-b", ramo, f"https://x-access-token:{E['GH_TOKEN']}@github.com/{R}.git", d)
    sh("git", "config", "user.name", "ensaio1752", cwd=d); sh("git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com", cwd=d); return d
def testa(d):
    p = sh(sys.executable, "testar.py", cwd=d, ok=True); return p.returncode == 0, (p.stdout + p.stderr).strip()[-300:]
def grava(d, msg): sh("git", "add", "-A", cwd=d); sh("git", "commit", "-q", "--allow-empty", "-m", msg, cwd=d)

def comecar():
    n = int(E["PEDIDO"]); o, t, vale = situa(n)
    if not vale: print("sem autorização: sai"); return sai(segue="nao")
    if b := bloqueios(o["number"]): print("espera", b); return sai(segue="nao")
    if pr_de(n): print("já há PR: sai"); return sai(segue="nao")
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
    p = plano(o, t, "construir"); d = clona(); r = modelo(p, d)
    if r["resultado"] == "ok":
        verde, log = testa(d)
        if not verde and not testa(clona())[0]: print("a main ficou vermelha: espera"); return sai(r={"resultado": "espera"})
        if not verde: r.update(resultado="falha", motivo="os testes ficaram vermelhos: " + log)
    if r["resultado"] != "ok": r["etapa"] = "construção"; return sai(r=r)
    if not situa(n)[2]: return sai(r={"resultado": "parou"})
    grava(d, f"Pedido #{n}: {o['title']}")
    try:
        sh("git", "push", "-qf", "origin", f"HEAD:refs/heads/{PRE}{n}" if not p.get("publica_errado") else "HEAD:refs/heads/ruim..nome", cwd=d)
        pr = pr_de(n) or api("pulls", "POST", title=f"[ensaio1752] {o['title']}", head=f"{PRE}{n}", base=BASE, draft=True,
                 body=f"Ensaio. Pedido #{n}, original #{o['number']}.\n\nTem volta? {r['tem_volta']}. Estrago: {r['estrago']}.\nComo experimentar: `python testar.py`.")
        r["pr"] = pr["number"]
    except RuntimeError as e: r.update(resultado="falha", etapa="publicação", motivo=str(e).replace("\n", " "))
    if p.get("morre_depois_da_pr", 0) >= TENT: print("queda depois da PR"); sys.exit(1)
    sai(r=r)

def mutacao(): time.sleep(5); sai(r={"pegos": 87})

def revisar():
    n = int(E["PEDIDO"]); o, t, vale = situa(n); c = json.loads(E["C"])
    if not vale: return sai(r={"resultado": "parou"})
    p = plano(o, t, "revisar"); d = clona(f"{PRE}{n}"); r = modelo(p, d)
    if r["resultado"] == "ok":
        verde, log = testa(d)
        if not verde: r.update(resultado="falha", motivo="o conserto da revisão deixou o teste vermelho: " + log)
    if r["resultado"] != "ok": r["etapa"] = "revisão"; return sai(r=r)
    if not situa(n)[2]: return sai(r={"resultado": "parou"})
    if p.get("arquivos"): grava(d, "Conserto da revisão"); sh("git", "push", "-q", "origin", f"HEAD:refs/heads/{PRE}{n}", cwd=d)
    mexe = [f for f in sh("git", "diff", "--name-only", f"origin/{BASE}...HEAD", cwd=d).split("\n") if f.startswith((".github/", "fabrica/"))]
    por = []
    if "grande" in (r["estrago"], c["estrago"]) and "nao" in (r["tem_volta"], c["tem_volta"]): por.append("grande e sem volta")
    if r["tela_fora"]: por.append("tela fora do protótipo")
    if mexe and not pai(o["number"]): por.append("mexe na Fábrica fora de um mapa")
    r["pergunta"] = ", ".join(por); sai(r=r, pergunta="sim" if por else "nao")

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
    if c.get("resultado") == "espera": return print("espera a main ficar verde")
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
def prontas(): return sorted([p for p in api(f"pulls?base={BASE}&state=open&per_page=100") if not p["draft"] and p["head"]["ref"].startswith(PRE) and situa(num(p))[2]], key=lambda p: p["number"])
def fila():
    conclui([p for p in api(f"pulls?base={BASE}&state=closed&per_page=10&sort=updated&direction=desc") if p["merged_at"] and p["head"]["ref"].startswith(PRE)])
    lote = prontas()[:3]; print("lote", [p["number"] for p in lote])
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
        sh("git", "push", "-qf", "origin", f"HEAD:refs/heads/{tmp}", cwd=d)
        api(f"statuses/{sha}", "POST", state="success", context="Ensaio Freios", description="conjunto testado na fila", target_url=LINK)
        for vez in range(4):                          # o status recém-posto pode demorar a valer
            p = sh("git", "push", "-q", "origin", f"HEAD:{BASE}", cwd=d, ok=True); print("push:", p.returncode, p.stderr[-150:])
            if not p.returncode: break
            time.sleep(3)
        sh("git", "push", "-q", "origin", "--delete", tmp, cwd=d, ok=True)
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
    vistos = set(); ativos = set(); ent = runs("entrega")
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
    elif not viva and prontas(): print("fila parada com PR pronta"); chama("fila")
    for i in api(f"issues?labels={FAZER}&state=open&per_page=100"):
        if i["number"] in ativos or "pull_request" in i or idade(i["updated_at"]) < 60: continue
        filhos = [s for s in api(f"issues/{i['number']}/sub_issues") if s["user"]["login"] == BOT]
        alvo = filhos[-1]["number"] if filhos else i["number"]
        if alvo in ativos or pr_de(alvo) or bloqueios(i["number"]): continue
        print("aviso perdido:", alvo); chama("entrega", pedido=str(alvo))
    todos = runs("religar", 100); parado = []
    for quem, evs in (("fora do GitHub", "workflow_dispatch"), ("do GitHub", "schedule")):
        u = next((r for r in todos if r["event"] == evs), None); q = idade(u["created_at"]) if u else None
        print("relógio", quem, "visto há", q and round(q), "s")
        if q is None or q > int(E["RELOGIO_MAX"]): parado.append((quem, q))
    for quem, q in parado:
        tit = f"[ensaio1752] Relógio {quem} parado"
        if not any(i["title"] == tit for i in api("issues?creator=github-actions%5Bbot%5D&state=open&per_page=100")):
            api("issues", "POST", title=tit, body=f"Última volta: {'nunca' if q is None else str(round(q)) + ' s atrás'}. Aviso único. {LINK}"); print("avisei relógio", quem)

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
        for j in api(f"actions/runs/{r['id']}/jobs?filter=all&per_page=100")["jobs"]:
            if not j["completed_at"] or j["conclusion"] == "skipped": continue
            x = ts(j["completed_at"]) // P
            if x in linhas: linhas[x].append({"fim": j["completed_at"], "pedido": n_do(r), "execucao": r["id"], "tentativa": j["run_attempt"], "etapa": j["name"].split(" ")[0], "resultado": j["conclusion"],
                "fila_s": max(0, ts(j["started_at"]) - ts(j["created_at"])), "trabalho_s": max(0, ts(j["completed_at"]) - ts(j["started_at"])), "fabrica": r["head_sha"][:7]})
    if E.get("GRAVACAO") == "quebrada": raise RuntimeError("gravação quebrada de propósito")
    import base64
    for x, nome in sorted(faltam.items()):
        api(f"contents/{nome}", "PUT", message=f"Números de {nome}", branch="ensaio1752-numeros", content=base64.b64encode("".join(json.dumps(l, ensure_ascii=False) + "\n" for l in linhas[x]).encode()).decode()); print("números:", nome, len(linhas[x]), "linhas")
globals()[sys.argv[1]]()
if sys.argv[1] == "religar":
    try: numeros()
    except Exception as e: print("números falharam, a próxima volta tenta de novo:", str(e)[:300])
