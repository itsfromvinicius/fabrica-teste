import hashlib
import posixpath
import re
import subprocess

from scripts.freios.registro_texto import linhas_do_corpo, trecho_da_secao

SECAO = "Entrega do dono"
SKILLS = ".agents/skills/"
LINKS = ".claude/skills/"
PASTAS = (SKILLS, ".github/workflows-desligados/", "docs/")
REGRAS_DE_AGENTE = ("agents.md", "claude.md")
CAMPOS = {
    "Frase": re.compile(r"Frase: «.{3,}»"),
    "Origem": re.compile(r"Origem: (?:mac|pc):\S.*"),
    "Quando": re.compile(r"Quando: \d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d"),
}
ARQUIVO = re.compile(r"\| `([^`]+)` \| `([0-9a-f]{64})` \| `([0-9a-f]{64})` \| .*\|")
COMUM = ("100644", "100755")
ATALHO = "120000"


def git(pasta, *comando):
    return subprocess.run(["git", "-C", pasta, *comando], capture_output=True, check=True).stdout


def mudancas(pasta, base, head):
    crua = git(pasta, "diff", "--raw", "--no-abbrev", "--no-renames", "-z", f"origin/{base}...{head}").decode("utf-8", "replace")
    partes = crua.split("\0")[:-1]
    for dados, caminho in zip(partes[::2], partes[1::2]):
        _, modo, _, objeto, estado = dados.split(" ")
        yield caminho, modo, objeto, estado


def falta_do_atalho(caminho, conteudo, declarados):
    nome = caminho[len(LINKS):]
    if conteudo == f"../../{SKILLS}{nome}".encode() and f"{SKILLS}{nome}/SKILL.md" in declarados:
        return None
    return f"{caminho} não é o atalho da skill entregue"


def falta_do_arquivo(mudanca, conteudo, declarados):
    caminho, modo, _, estado = mudanca
    if estado != "A":
        return f"{caminho} já existia: entrega do dono só traz arquivo novo"
    if modo == ATALHO and caminho.startswith(LINKS):
        return falta_do_atalho(caminho, conteudo, declarados)
    if modo not in COMUM or not caminho.startswith(PASTAS) or posixpath.basename(caminho).lower() in REGRAS_DE_AGENTE:
        return f"{caminho} não entra como entrega do dono"
    if declarados.get(caminho) != hashlib.sha256(conteudo).hexdigest():
        return f"{caminho} não bate com o sha256 escrito na PR"
    return None


def faltas_da_entrega(corpo, base, head, pasta):
    trecho = trecho_da_secao(linhas_do_corpo(corpo), SECAO)
    if trecho is None:
        return None
    linhas = [linha.crua.strip() for linha in trecho if linha.vale]
    faltas = [f"a seção \"{SECAO}\" não tem a linha {campo}" for campo, forma in CAMPOS.items() if not any(map(forma.fullmatch, linhas))]
    declarados = {achado.group(1): achado.group(3) for achado in map(ARQUIVO.fullmatch, linhas) if achado}
    try:
        vistas = [(mudanca, git(pasta, "cat-file", "blob", mudanca[2]) if mudanca[3] == "A" else b"") for mudanca in mudancas(pasta, base, head)]
    except (OSError, subprocess.CalledProcessError):
        return [*faltas, "não consegui ler no git o que a PR muda"]
    if not vistas:
        faltas.append("a PR não traz arquivo nenhum")
    faltas += filter(None, (falta_do_arquivo(mudanca, conteudo, declarados) for mudanca, conteudo in vistas))
    return faltas
