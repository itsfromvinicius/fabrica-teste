import os
import re
import sys

Fail = None
crew = None

REPO = "home-repo"
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDA_E_VOLTA = re.compile(r"(?:two-way|ida e volta)\s*(?:$|:(?!.*(?:one-way|sem volta)))", re.I)
DELICADOS = re.compile(r"segredo|secret|senha|token|login|licen[cs]|publicar", re.I)


def freios():
    if RAIZ not in sys.path:
        sys.path.append(RAIZ)
    from scripts.fabrica import agente
    from scripts.freios import github_api, registro_da_pr, registro_texto
    return agente, github_api, registro_da_pr, registro_texto


def travas(arquivos):
    agente = freios()[0]
    protegidos = tuple(p.lower() for p in agente.PROTEGIDOS)
    return [a for a in arquivos if a.lower().startswith(protegidos) or a.lower().split("/")[-1] in agente.NOMES
            or not a.startswith("docs/") and DELICADOS.search(a)]


def portas_do_corpo(corpo):
    texto = freios()[3]
    return texto.valores_de([linha.texto for linha in texto.linhas_que_valem(corpo)], "Door")


def portas_do_revisor(registros, head):
    registro, texto = freios()[2:]
    return [porta for textos in registro.do_head_de(registro.com_veredito(registros), head) for porta in texto.valores_de(textos, "Porta")]


def tem_volta(portas):
    return bool(portas) and all(IDA_E_VOLTA.match(porta) for porta in portas)


def motivos(slug, head, dados):
    registro = freios()[2]
    corpo, presos = portas_do_corpo(dados["corpo"]), travas(dados["arquivos"])
    vale, recado = registro.conferir(registro.pr_lida(dados, slug, RAIZ))
    conferido = {
        "o head da PR não é o commit que você conferiu": dados["head"] != head,
        "o repositório %s publica a partir da main" % slug: slug.split("/")[-1].lower() != REPO,
        "a PR não entra direto na main": dados["base"] != "main",
        "o corpo precisa de uma única linha **Door:** dizendo two-way, sem ressalva": len(corpo) != 1 or not tem_volta(corpo),
        "o revisor não confirmou a porta (linha «Porta: two-way» no registro deste commit)": not tem_volta(portas_do_revisor(dados["registros"], head)),
        "mexe em trava, segredo, licença ou código que publica: %s" % ", ".join(presos[:3]): bool(presos),
        "não consegui ler os arquivos da PR": not dados["arquivos"],
        recado: not vale,
    }
    return [motivo for motivo, falta in conferido.items() if falta]


def conferir(ficha):
    passo, api = crew.module("crew_mesclar").PASSO, freios()[1]
    try:
        dados = api.ler_pr(api.Cliente(dict(os.environ, GITHUB_REPOSITORY=ficha["slug"])), ficha["numero"])
    except (api.ErroDoGitHub, OSError) as e:
        raise Fail(passo, "não li a PR %s para saber se tem volta: %s" % (ficha["pr"], e)) from e
    achados = motivos(ficha["slug"], ficha["head"], dados)
    if achados:
        raise Fail(passo, "%s não entra sem o chief geral: %s. O que falta no corpo ou na revisão, peça a quem fez; se for sem volta, mande "
                   "`crew.py tell chief \"SEM VOLTA %s <sha>: o que muda, o que não se desfaz, sua recomendação\"`" % (ficha["pr"], "; ".join(achados), ficha["pr"]))
