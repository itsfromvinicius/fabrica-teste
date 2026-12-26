import hashlib
import re
from typing import NamedTuple

from scripts.fabrica.agente import MODOS_DE_LIGACAO
from scripts.freios.registro_texto import (
    linhas_que_valem,
    sem_caixa_nem_acento,
    valores_de,
)

IDA_E_VOLTA, SEM_VOLTA, SEM_LINHA = "ida e volta", "sem volta", "falta a linha Door"
DE_IDA_E_VOLTA = ("two-way", "two way", "ida e volta")
DE_SEM_VOLTA = ("one-way", "one way", "sem volta")
RESSALVA = re.compile(r"one[- ]way|sem volta|irreversivel|nao (tem|ha) volta")
RESPOSTAS = ("ida_e_volta", "sem_volta", "nao_sei")
PERIGOS = {"muda_dado_gravado": "muda dado gravado", "efeito_para_fora": "tem efeito para fora", "publica_ou_apaga_na_conta": "publica ou apaga na conta do dono",
           "mexe_em_segredo_ou_login": "mexe em segredo ou login", "afrouxa_trava_ou_freio": "afrouxa trava ou freio"}
SIM_OU_NAO = (*PERIGOS, "revert_basta")
VETOS = {
    "a Fábrica, os workflows, os freios e as travas": re.compile(
        r"\.github/|\.sandcastle/|scripts/(fabrica|freios)/|\.githooks/|\.husky/|\.pi/|\.claude/|\.agents/|\.git(modules|attributes)$|(.*/)?(agents|claude|coding_standards)\.md$|(.*/)?\.mcp\.json$"
        r"|(model_routing|repos)\.json$|scripts/(crew_(mesclar|uma_revisao|autopull|autoatualiza|pronto|revisor_auto|triagem\w*)|secondmate_regras|\w+_trava)\.py$"),
    "segredo e login": re.compile(r"(.*/)?(test_)?(segredos?|logins?|acessos?|senhas?|tokens?|credenciais|credentials)(_\w+)?(\.\w+|/.*)$|(.*/)?\.env(\..+)?$|(.*/)?(test_)?x_conta\.py$"),
    "código que publica ou apaga na conta do dono": re.compile(r"(.*/)?(publicar|posts?_\w+|hostinger\w*)(/.+|\.\w+)$"),
    "licença": re.compile(r"(.*/)?(licen[cs]e|licenca|copying|notice)([-.].*)?$"),
}
NAO_PUBLICAM_DA_MAIN = ("itsfromvinicius/home-repo", "itsfromvinicius/fabrica-teste")
CABECALHO = re.compile(r":\d{6} \d{6} [0-9a-f]+ [0-9a-f]+ [A-Z]\d*")
MOSTRA = 5


class Pedido(NamedTuple):
    repo: str
    bruto: str
    corpo: str
    revisor: dict


def mudancas(bruto):
    campos = bruto.split("\0")
    return [(cabecalho.split(" ")[-1], caminho) for cabecalho, caminho in zip(campos[::2], campos[1::2], strict=False)]


def cortada(bruto):
    campos = bruto.split("\0")
    inteira = all(CABECALHO.fullmatch(cabecalho) for cabecalho in campos[:-1:2]) and all(campos[1:-1:2])
    return len(campos) < 3 or campos[-1] != "" or len(campos) % 2 == 0 or not inteira


def lista_curta(caminhos):
    resto = f" e mais {len(caminhos) - MOSTRA}" if len(caminhos) > MOSTRA else ""
    return ", ".join(caminhos[:MOSTRA]) + resto


def ligacoes(bruto):
    campos = bruto.split("\0")
    return [caminho for cabecalho, caminho in zip(campos[::2], campos[1::2], strict=False)
            if set(cabecalho.lstrip(":").split(" ")[:2]) & set(MODOS_DE_LIGACAO)]


def vetos(repo, bruto):
    caminhos = [caminho for _, caminho in mudancas(bruto)]
    achados = {nome: [c for c in caminhos if regra.match(sem_caixa_nem_acento(c))] for nome, regra in VETOS.items()}
    achados["link simbólico ou submódulo"] = ligacoes(bruto)
    motivos = [f"mexe em {nome}: {lista_curta(ruins)}" for nome, ruins in achados.items() if ruins]
    if cortada(bruto):
        motivos.append("a lista de mudanças veio vazia ou cortada")
    if repo.lower() not in NAO_PUBLICAM_DA_MAIN:
        motivos.append("este repositório não está entre os que sabidamente não publicam a partir da main")
    return motivos


def visiveis(corpo):
    return [linha.texto for linha in linhas_que_valem(corpo) if not re.match(r" {4}|\t", linha.crua)]


def porta_do_autor(corpo):
    textos = visiveis(corpo)
    ditas = [sem_caixa_nem_acento(dita) for dita in valores_de(textos, "Door")]
    if len(ditas) != 1:
        return SEM_LINHA, "o corpo precisa de uma única linha «Door: two-way» ou «Door: one-way»"
    if ditas[0].startswith(DE_SEM_VOLTA):
        return SEM_VOLTA, "o autor diz que é sem volta"
    if ditas[0] not in DE_IDA_E_VOLTA:
        return SEM_LINHA, f"a linha Door leva só a palavra; a explicação vai na linha de baixo: {ditas[0][:80]}"
    if any(RESSALVA.search(sem_caixa_nem_acento(texto)) for texto in textos):
        return SEM_LINHA, "o corpo diz two-way na linha Door e fala de sem volta em outra linha"
    return IDA_E_VOLTA, None


def resposta_inteira(dita):
    if not isinstance(dita, dict) or set(dita) != {"qual", "motivo", *SIM_OU_NAO}:
        return False
    motivo = dita["motivo"]
    return dita["qual"] in RESPOSTAS and isinstance(motivo, str) and motivo.strip() != "" and all(isinstance(dita[campo], bool) for campo in SIM_OU_NAO)


def falta_do_revisor(dita):
    if not resposta_inteira(dita):
        return "a resposta do revisor sobre a porta veio incompleta ou fora do formato"
    if dita["qual"] != "ida_e_volta":
        return f"o revisor não confirma a volta ({dita['qual']}): {dita['motivo']}"
    ruins = [nome for campo, nome in PERIGOS.items() if dita[campo]]
    if not dita["revert_basta"]:
        ruins.append("o revert não basta")
    return f"o revisor diz ida e volta, mas aponta: {', '.join(ruins)}" if ruins else None


def decidir(pedido):
    motivos = vetos(pedido.repo, pedido.bruto)
    contra = falta_do_revisor(pedido.revisor)
    if contra:
        motivos.append(contra)
    dita, falta = porta_do_autor(pedido.corpo)
    if dita == SEM_VOLTA or motivos:
        return SEM_VOLTA, motivos + ([falta] if falta else [])
    return dita, [falta] if falta else []


def sem_a_porta(corpo):
    return "\n".join(linha for linha in (corpo or "").splitlines()
                     if not re.search(r"\b(door|porta|two[- ]way|one[- ]way|ida e volta|sem volta)\b", sem_caixa_nem_acento(linha)))


def marca_do_corpo(corpo):
    return hashlib.sha256((corpo or "").replace("\r\n", "\n").encode()).hexdigest()
