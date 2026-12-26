import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

Fail = None
crew = None

PASSO = "passar"
SKILLS = ".agents/skills/"
LINKS = ".claude/skills/"
DESLIGADOS = ".github/workflows-desligados/"
DOCS = "docs/"
NOME = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
EVENTO = re.compile(r"^(?:on|\"on\"|'on'):", re.M)
JOBS = re.compile(r"^jobs:", re.M)
TETO_DE_ARQUIVOS = 60
AJUDA = ("bring in something the owner handed over (a skill folder, a workflow or a new document): copies it, strips what the brakes refuse, "
         "opens the PR with its text ready. Only new files; a workflow comes in switched off")


def rodar(argv, cwd, entrada=None):
    feito = subprocess.run(argv, cwd=cwd, input=entrada, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, check=False)
    if feito.returncode:
        raise Fail(PASSO, "%s: %s" % (" ".join(argv[:3]), (feito.stderr or feito.stdout).strip()[-1500:]))
    return feito.stdout.strip()


def bytes_de(caminho):
    if not stat.S_ISREG(os.lstat(caminho).st_mode):
        raise Fail(PASSO, "%s não é arquivo comum; atalho não entra" % caminho)
    with open(caminho, "rb") as f:
        return f.read()


def arquivos_de(origem):
    if os.path.islink(origem) or not os.path.exists(origem):
        raise Fail(PASSO, "a origem %s não existe ou é um atalho" % origem)
    if os.path.isfile(origem):
        return {"": bytes_de(origem)}
    achados = {}
    for pasta, pastas, nomes in os.walk(origem):
        for nome in [*nomes, *(p for p in pastas if os.path.islink(os.path.join(pasta, p)))]:
            caminho = os.path.join(pasta, nome)
            achados[os.path.relpath(caminho, origem).replace(os.sep, "/")] = bytes_de(caminho)
            if len(achados) > TETO_DE_ARQUIVOS:
                raise Fail(PASSO, "mais de %d arquivos: confira se a pasta é mesmo a da entrega" % TETO_DE_ARQUIVOS)
    return achados


def texto_de(conteudo):
    try:
        return conteudo.decode("utf-8")
    except UnicodeDecodeError:
        return None


def destino_de(origem, arquivos):
    nome = os.path.basename(os.path.abspath(origem))
    if "SKILL.md" in arquivos:
        return SKILLS + nome
    texto = texto_de(arquivos.get("", b"")) or ""
    extensao = os.path.splitext(nome)[1]
    if extensao in (".yml", ".yaml") and EVENTO.search(texto) and JOBS.search(texto):
        return DESLIGADOS + nome
    if extensao == ".md" and nome != "SKILL.md":
        return DOCS + nome
    raise Fail(PASSO, "não sei onde %s entra: não é pasta com SKILL.md, workflow nem documento .md. Diga o destino" % nome)


def conferir_destino(destino, arquivos):
    raiz = next((r for r in (SKILLS, DESLIGADOS, DOCS) if destino.startswith(r)), None)
    partes = destino.split("/")
    if raiz is None or "" in partes or "." in partes or ".." in partes:
        raise Fail(PASSO, "destino %s recusado: só %s<nome>, %s<arquivo> ou %s<arquivo>" % (destino, SKILLS, DESLIGADOS, DOCS))
    if (raiz == SKILLS) != ("SKILL.md" in arquivos) or (raiz != SKILLS and set(arquivos) != {""}):
        raise Fail(PASSO, "a origem não combina com o destino %s" % destino)
    if raiz == SKILLS and not NOME.fullmatch(destino[len(SKILLS):]):
        raise Fail(PASSO, "o nome da skill só tem letra minúscula, número e hífen: %s" % destino)
    if raiz == DESLIGADOS and not re.fullmatch(r"[\w-]+\.ya?ml", destino[len(DESLIGADOS):]):
        raise Fail(PASSO, "workflow entra como %s<nome>.yml" % DESLIGADOS)
    if raiz == DOCS and not destino.endswith(".md"):
        raise Fail(PASSO, "em docs/ só entra documento .md")


def sem_comentario(caminho, texto, raiz):
    if raiz not in sys.path:
        sys.path.insert(0, raiz)
    from scripts.freios.lexico import COMENTARIOS_POR_EXTENSAO, comentarios_python
    extensao = os.path.splitext(caminho)[1].lower()
    if extensao == ".py":
        if comentarios_python(texto):
            raise Fail(PASSO, "%s tem comentário em Python, que não sei tirar sem risco: tire à mão e passe de novo" % caminho)
        return texto
    if extensao not in COMENTARIOS_POR_EXTENSAO:
        return texto
    linhas, inicio = [], 0
    cortes = list(COMENTARIOS_POR_EXTENSAO[extensao](texto))
    for linha in texto.splitlines(keepends=True):
        fim = inicio + len(linha)
        fica = "".join(letra for i, letra in enumerate(linha, inicio) if not any(a <= i < b for a, b in cortes))
        mexida = any(a < fim and b > inicio for a, b in cortes)
        if not mexida or (inicio == 0 and linha.startswith("#!")):
            linhas.append(linha)
        elif fica.strip():
            linhas.append(fica.rstrip() + "\n")
        inicio = fim
    return "".join(linhas)


def limpar(caminho, conteudo, raiz):
    texto = texto_de(conteudo)
    if texto is None:
        raise Fail(PASSO, "%s não é texto em UTF-8; binário não entra por aqui" % caminho)
    return sem_comentario(caminho, texto.replace("\r\n", "\n"), raiz).encode("utf-8")


def soma(conteudo):
    return hashlib.sha256(conteudo).hexdigest()


def preparar(origem, destino, raiz):
    arquivos = arquivos_de(origem)
    destino = (destino or destino_de(origem, arquivos)).rstrip("/")
    conferir_destino(destino, arquivos)
    entrega = {}
    for relativo, conteudo in sorted(arquivos.items()):
        caminho = destino + ("/" + relativo if relativo else "")
        entrega[caminho] = (conteudo, limpar(caminho, conteudo, raiz))
    return destino, entrega


def so_o_que_falta(entrega, arvore):
    novos = {}
    for caminho, (original, limpo) in entrega.items():
        alvo = os.path.join(arvore, caminho)
        if not os.path.lexists(alvo):
            novos[caminho] = (original, limpo)
        elif os.path.islink(alvo) or not os.path.isfile(alvo) or bytes_de(alvo) != limpo:
            raise Fail(PASSO, "%s já existe na main e é diferente. O dono decide: trocar, juntar ou deixar como está" % caminho)
    return novos


def corpo(destino, novos):
    tabela = ["| Arquivo | sha256 do original | O que mudou |", "|---|---|---|"]
    for caminho, (original, limpo) in novos.items():
        tabela.append("| `%s` | `%s` | %s |" % (caminho, soma(original), "nada" if original == limpo else "sem comentário e fim de linha, que os freios recusam"))
    desligado = ["", "O workflow entra desligado: o GitHub não lê `%s`. Ligar é o sim do dono." % DESLIGADOS] if destino.startswith(DESLIGADOS) else []
    return "\n".join([
        "## Summary", "", "Traz `%s`, pronto, como declarado: entregue pelo dono. Só arquivos novos." % destino, *desligado, "",
        "## Evidence", "", *tabela, "", "Quem abriu esta PR foi `crew.py passar`. A origem é a declarada no comando; ela não está provada.", "",
        "## Merge Danger", "", "**Door:** two-way", "", "**Blast Radius:** só quem usar os arquivos novos. Reverter os tira.", "",
        "Atenção: %s" % ("BAIXA" if destino.startswith(DOCS) else "ALTA"), "", "Categoria: recurso", "", "Sem issue", ""])


def escrever(arvore, destino, novos):
    for caminho, (_, limpo) in novos.items():
        alvo = os.path.join(arvore, caminho)
        os.makedirs(os.path.dirname(alvo), exist_ok=True)
        with open(alvo, "wb") as f:
            f.write(limpo)
        os.chmod(alvo, 0o755 if limpo.startswith(b"#!") else 0o644)
    if destino.startswith(SKILLS):
        link = os.path.join(arvore, LINKS + destino[len(SKILLS):])
        if not os.path.lexists(link):
            os.symlink("../../" + destino, link)
            return [*novos, LINKS + destino[len(SKILLS):]]
    return list(novos)


def abrir(arvore, destino, novos, ramo):
    caminhos = escrever(arvore, destino, novos)
    titulo = "%s: entrega do dono" % destino
    rodar(["git", "switch", "-q", "-c", ramo], arvore)
    rodar(["git", "add", "--", *caminhos], arvore)
    rodar(["git", "commit", "-q", "-m", titulo], arvore)
    rodar(["git", "push", "-q", "origin", "HEAD:refs/heads/" + ramo], arvore)
    url = rodar(["gh", "pr", "create", "--base", "main", "--head", ramo, "--title", titulo, "--body-file", "-"], arvore, corpo(destino, novos))
    return url.splitlines()[-1], rodar(["git", "rev-parse", "HEAD"], arvore)


def passar(a):
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    destino, entrega = preparar(a.origem, a.destino, raiz)
    marca = soma(json.dumps({caminho: soma(original) for caminho, (original, _) in entrega.items()}, sort_keys=True).encode())[:10]
    ramo = "pi/do-dono-%s-%s" % (re.sub(r"[^a-z0-9]+", "-", os.path.basename(destino).lower()).strip("-"), marca)
    rodar(["git", "fetch", "-q", "origin", "main"], raiz)
    if rodar(["git", "ls-remote", "--heads", "origin", "refs/heads/" + ramo], raiz):
        raise Fail(PASSO, "esta entrega já foi passada, no ramo %s" % ramo)
    temporaria = tempfile.mkdtemp(prefix="crew-passar-")
    arvore = os.path.join(temporaria, "arvore")
    try:
        rodar(["git", "worktree", "add", "-q", "--detach", arvore, "origin/main"], raiz)
        novos = so_o_que_falta(entrega, arvore)
        if not novos:
            return dict(ok=True, destino=destino, next="já está na main, igual; nada a fazer")
        if a.dry_run:
            return dict(ok=True, destino=destino, arquivos=sorted(novos), ramo=ramo)
        url, head = abrir(arvore, destino, novos, ramo)
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", arvore], cwd=raiz, capture_output=True, check=False)
        subprocess.run(["git", "branch", "-D", ramo], cwd=raiz, capture_output=True, check=False)
        shutil.rmtree(temporaria, ignore_errors=True)
    return dict(ok=True, pr=url, head=head, destino=destino, arquivos=sorted(novos), next="a origem não está provada: a PR segue com revisor")


def registrar(sub):
    s = sub.add_parser(PASSO, help=AJUDA)
    s.add_argument("--do-dono", dest="origem", required=True, metavar="ORIGEM", help="the folder or file the owner handed over")
    s.add_argument("destino", nargs="?", help="where it goes; without it, the kind of file decides")
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(fn=passar)
