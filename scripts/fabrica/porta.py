import re
import sys
from typing import NamedTuple

from scripts.fabrica.agente import proibidos
from scripts.fabrica.no_ar import bibliotecas, falta_da_lista, no_ar, preso
from scripts.freios.registro_texto import (
    linhas_que_valem,
    sem_caixa_nem_acento,
    valores_de,
)

IDA_E_VOLTA, SEM_VOLTA = "ida e volta", "sem volta"
LIVRES = (
    re.compile(r"docs/(adr|research)/[^/]+\.md"),
    re.compile(r"scripts/(aprender|coletor)/([\w-]+/)*test_\w+\.py"),
    re.compile(r"scripts/(pesquisa|video)/([\w-]+/)*\w+\.py"),
)
DE_IDA_E_VOLTA = ("two-way", "ida e volta")
RISCOS_LIVRES = ("BAIXA", "MÉDIA")
MOSTRA = 5


class Pedido(NamedTuple):
    bruto: str
    corpo: str
    risco: str


def mudancas(bruto):
    campos = bruto.split("\0")
    return [(cabecalho.split(" ")[-1], caminho) for cabecalho, caminho in zip(campos[::2], campos[1::2], strict=False)]


def cortada(bruto):
    campos = bruto.split("\0")
    inteira = all(re.fullmatch(r":\d{6} \d{6} [0-9a-f]+ [0-9a-f]+ [A-Z]\d*", cabecalho) for cabecalho in campos[:-1:2])
    return campos[-1] != "" or len(campos) % 2 == 0 or not inteira or not all(campos[1:-1:2])


def sombras(bruto, nomes):
    return [caminho for estado, caminho in mudancas(bruto)
            if estado == "A" and any(parte.partition(".")[0] in nomes for parte in caminho.split("/")[2:])]


def presos(bruto):
    ruins = set(proibidos(bruto))
    return [caminho for estado, caminho in mudancas(bruto)
            if caminho in ruins or estado not in ("A", "M") or not any(livre.fullmatch(caminho) for livre in LIVRES)]


def falta_no_corpo(corpo):
    ditas = valores_de([linha.texto for linha in linhas_que_valem(corpo)], "Door")
    if len(ditas) != 1:
        return "o corpo não diz uma única porta na linha Door"
    dita = sem_caixa_nem_acento(ditas[0])
    return None if dita in DE_IDA_E_VOLTA else f"o corpo não diz só que a porta é de ida e volta: {ditas[0][:80]}"


def lista_curta(caminhos):
    resto = f" e mais {len(caminhos) - MOSTRA}" if len(caminhos) > MOSTRA else ""
    return ", ".join(caminhos[:MOSTRA]) + resto


def decidir(pedido, vivos, nomes=sys.stdlib_module_names):
    bruto, corpo, risco = pedido
    motivos = []
    if not mudancas(bruto):
        motivos.append("não há mudança para conferir")
    if cortada(bruto):
        motivos.append("a lista de mudanças veio cortada")
    fora = presos(bruto)
    if fora:
        motivos.append("fora da lista do que entra sozinho: " + lista_curta(fora))
    ligados = [caminho for _, caminho in mudancas(bruto) if caminho not in fora and preso(caminho, vivos)]
    if ligados:
        motivos.append("um serviço ligado usa: " + lista_curta(ligados))
    iguais = sombras(bruto, nomes)
    if iguais:
        motivos.append("arquivo novo com nome de biblioteca: " + lista_curta(iguais))
    if risco not in RISCOS_LIVRES:
        motivos.append(f"o revisor viu risco {risco or 'nenhum'}")
    motivos.append(falta_no_corpo(corpo))
    motivos = [motivo for motivo in motivos if motivo]
    return (SEM_VOLTA if motivos else IDA_E_VOLTA), motivos


def decidir_na_main(raiz, pedido, lista, hoje):
    vencida = falta_da_lista(lista, hoje)
    if vencida:
        return SEM_VOLTA, [vencida]
    vivos = no_ar(raiz, lista, [caminho for _, caminho in mudancas(pedido.bruto)])
    return decidir(pedido, vivos, bibliotecas(raiz))
