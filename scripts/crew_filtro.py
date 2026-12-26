import json
import os
import re
import sys

Fail = None
crew = None

TIPOS = ("decisao", "merge", "risco", "resultado", "travado")
DOS_MOTIVOS = {"DECISÃO DO DONO": "decisao", "SEM VOLTA": "merge", "PROBLEMA": "travado", "RESUMO": "resultado"}
DOS_AVISOS = {"decision_needed": "decisao", "main_vermelha": "risco", "retomada_esgotada": "travado", "maquina_muda": "travado"}
COBRAR = {"decisao", "merge", "travado", "sinal"}
TETO_HORA = 2
REPETIDA_HORAS = 12
RISCO_REPETIDO_MINUTOS = 15
COISA = r"(segredo|senha|token|chave|credencia\w*|dados? pessoa\w*|conversa particular|cpf)"
FORA = r"(vazad|vazou|vazar|vazamento|expost|exposiç|público|publicad|no histórico)"
NEGADO = re.compile(r"\b(sem|nenhum|nenhuma|trava de|busca de|freio de)\s+(o |a )?(%s|%s)\w*" % (COISA, FORA), re.I)
EXPOSTO = re.compile(r"\b%s\b.{0,120}?%s|%s.{0,120}?\b%s\b" % (COISA, FORA, FORA, COISA), re.I)
SINAL = re.compile(r"\b(dono|dinheiro|cobran[çc]\w*|fatura\w*|pagamento|pagar|compra\w*|segurança|segredo|senha|token|chaves?|credencia\w*|bloquead\w*|suspens\w*|banid\w*|dados?)\b"
                   r"|R\$|US\$|\b(às|as|até|antes das|depois das|para as|hoje)\s+\d{1,2}(:\d{2}|h\b)", re.I)
DO_ROBO = re.compile(r"saiu da lista do dono: «[^»]*», ele respondeu: Saiu pelo robô[^|]*")
SO_MOLDURA = re.compile(r"\[mesa\] novo na página do dono:|Ver tudo e pôr em dia: emdia|[|\s]")
DA_PAGINA = ("[mesa]", "[página do dono]")
FALA_DO_DONO = re.compile(r"\bo dono (respondeu|escreveu|encerrou|anotou|tocou|mandou)\b")
COBRAR_MINUTOS = 15


def arquivo(nome):
    return os.path.join(crew.STATE, "_chief", nome)


def falhou(dados):
    sys.stderr.write(json.dumps(dados, ensure_ascii=False) + "\n")


def config():
    return crew.file_state(arquivo("filtro.json"))


def ligado():
    return bool(config())


def tipo_de(texto, tipo):
    if tipo:
        return tipo if tipo in TIPOS else None
    motivo = crew.module("crew_chefes_portao").MOTIVOS.match(texto)
    return DOS_MOTIVOS[motivo.group().strip()] if motivo else None


def exposto(texto):
    return bool(EXPOSTO.search(NEGADO.sub(" ", " ".join(texto.split()))))


def com_sinal(texto):
    return bool(SINAL.search(NEGADO.sub(" ", " ".join(texto.split()))))


def frente_de(quem):
    frentes = config().get("frentes", {})
    if quem in frentes:
        return quem
    prefixos = [(len(prefixo), frente) for frente, lista in frentes.items() for prefixo in lista if quem.startswith(prefixo)]
    return max(prefixos)[1] if prefixos else config().get("padrao")


def chave(tipo, texto, assunto):
    if assunto:
        return "%s %s" % (tipo, assunto.casefold())
    decisoes = sorted(set(re.findall(r"\bD\d+\b", texto)))
    if decisoes and tipo != "risco":
        return " ".join(decisoes)
    refs = sorted(set(re.findall(r"#\d+\b", texto)))
    if refs and tipo != "risco":
        return "%s %s" % (tipo, " ".join(refs))
    return "%s %s" % (tipo, " ".join(texto.casefold().split()))


def historia():
    caminho = arquivo("filtro.jsonl")
    return crew.jsonl_entries(caminho, crew.jsonl_lines(caminho))[0][-2000:]


def anotar(linha):
    os.makedirs(arquivo(""), exist_ok=True)
    with open(arquivo("filtro.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(linha, ensure_ascii=False) + "\n")


def recusa(pedido, antes):
    frente, tipo, assunto_chave, agora = (pedido[campo] for campo in ("frente", "tipo", "chave", "t"))
    if not tipo:
        return "sem tipo"
    janela = RISCO_REPETIDO_MINUTOS * 60 if tipo == "risco" else REPETIDA_HORAS * 3600
    if any(h["passou"] and h["chave"] == assunto_chave and agora - h["t"] < janela for h in antes):
        return "repetida"
    teto = config().get("teto_hora", TETO_HORA)
    if tipo != "risco" and sum(h["passou"] and h["tipo"] != "risco" and h["frente"] == frente and agora - h["t"] < 3600 for h in antes) >= teto:
        return "teto da hora"
    return None


def registrar(quem, texto):
    os.makedirs(arquivo(""), exist_ok=True)
    hora = crew.datetime.datetime.fromtimestamp(crew.time.time()).strftime("%d/%m %H:%M")
    with open(arquivo("%s.frente.md" % re.sub(r"[^A-Za-z0-9_-]", "_", quem)), "a", encoding="utf-8") as f:
        f.write("- [%s, %s] %s\n" % (quem, hora, " ".join(texto.split())))


def levar_a_frente(quem, frente, texto):
    if not frente or frente == quem:
        return None
    try:
        crew.module("crew_chefes").entregar_ao_colega(quem, frente, texto)
    except (Fail, OSError, ValueError, KeyError) as e:
        falhou(dict(ok=False, step="filtro", error="%s não recebeu: %s" % (frente, getattr(e, "error", e))))
        return None
    return frente


def da_pagina(linha):
    if not linha.startswith(DA_PAGINA) or not ligado():
        return True
    resto = DO_ROBO.sub("", linha)
    if resto != linha and not SO_MOLDURA.sub("", resto):
        anotar(dict(t=crew.time.time(), quem="pagina", frente=None, tipo=None, chave=None, passou=False, motivo="robô", texto=linha[:1500]))
        return False
    if not FALA_DO_DONO.search(resto[:200]) and "», ele respondeu:" not in resto:
        return not filtrar("pagina", linha)
    try:
        with crew.module("crew_fila").trancar(arquivo("filtro.jsonl"), "filtro", "o filtro está trancado"):
            agora, assunto_chave = crew.time.time(), chave("dono", re.sub(r"\([a-z]-[0-9a-f]+\)", "", linha), "")
            repetida = any(h["chave"] == assunto_chave and agora - h["t"] < REPETIDA_HORAS * 3600 for h in historia())
            anotar(dict(t=agora, quem="pagina", frente=None, tipo="dono", chave=assunto_chave, passou=not repetida,
                        motivo="repetida" if repetida else None, texto=linha[:1500]))
    except (Fail, OSError, ValueError, KeyError) as e:
        falhou(dict(ok=False, step="filtro", error=str(getattr(e, "error", e))))
        return True
    return not repetida


def filtrar(quem, texto, tipo=None, **opcoes):
    assunto, repassar = opcoes.get("assunto"), opcoes.get("repassar", True)
    if not ligado():
        return None
    try:
        with crew.module("crew_fila").trancar(arquivo("filtro.jsonl"), "filtro", "o filtro está trancado"):
            frente, agora = frente_de(quem) or quem, crew.time.time()
            achado = "risco" if opcoes.get("urgente") or exposto(texto) else tipo_de(texto, tipo)
            if not achado and opcoes.get("sinais") and com_sinal(texto):
                achado = "sinal"
            assunto_chave = chave(achado, texto, assunto)
            antes = historia()
            motivo = recusa(dict(frente=frente, tipo=achado, chave=assunto_chave, t=agora), antes)
            if motivo:
                registrar(quem, texto)
            entregue = any(h.get("para") and h["chave"] == assunto_chave and agora - h["t"] < REPETIDA_HORAS * 3600 for h in antes)
            para = levar_a_frente(quem, frente, texto) if motivo and repassar and motivo != "repetida" and not entregue else None
            anotar(dict(t=agora, quem=quem, frente=frente, tipo=achado, chave=assunto_chave, passou=not motivo, motivo=motivo, para=para, texto=texto[:1500]))
    except (Fail, OSError, ValueError, KeyError) as e:
        falhou(dict(ok=False, step="filtro", error=str(getattr(e, "error", e))))
        return None
    if not motivo:
        return None
    return dict(motivo=motivo, para=para)


def dos_avisos(caixa, itens):
    if caixa != crew.module("crew_chefes").SUPERIOR or not ligado() or os.environ.get(crew.module("crew_vigia").ENSAIO):
        return itens
    rotina = crew.module("crew_rotina")
    calados = rotina.CALADOS - rotina.DA_FRENTE
    sobem = []
    for item in itens:
        if not isinstance(item, dict):
            item_texto, tipo, quem, acao = item, None, "vigia", True
        else:
            item_texto, tipo, quem, acao = item["texto"], DOS_AVISOS.get(item["kind"]), item.get("worker") or "vigia", item["kind"] not in calados
            if quem == crew.module("crew_chefes").SUPERIOR and item["kind"] == "decision_needed":
                tipo, acao = None, False
            if item["kind"] == "question_for_chief" and quem in config().get("frentes", {}):
                tipo = "decisao"
        if not filtrar(quem, item_texto, tipo, repassar=acao):
            sobem.append(item)
    return sobem


def cobrar(agora_mesmo=False):
    if not ligado():
        return
    antes, agora = historia(), crew.time.time()
    cobradas = {t for h in antes for t in h.get("cobra") or []}
    presas = [h for h in antes if h["motivo"] == "teto da hora" and h["tipo"] in COBRAR and h["t"] not in cobradas]
    if not presas or (not agora_mesmo and agora - min(h["t"] for h in presas) < COBRAR_MINUTOS * 60):
        return
    chefes = crew.module("crew_chefes")
    chefes.escrever(chefes.SUPERIOR, "[time] %d urgente(s) seguro(s) pelo teto da hora: %s" % (
        len(presas), " || ".join("%s: %s" % (h["quem"], " ".join(h["texto"].split())[:300]) for h in presas)))
    anotar(dict(t=agora, quem="filtro", frente=None, tipo="cobranca", chave="", passou=False, motivo="cobranca", cobra=[h["t"] for h in presas], texto=""))
