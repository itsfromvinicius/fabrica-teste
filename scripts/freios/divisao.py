import posixpath
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations

from scripts.freios import divisao_md, divisao_python

ANALISADORES = {".py": divisao_python.blocos, ".md": divisao_md.blocos}
PALAVRAS = re.compile(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])")
VAZIAS = set("a as o os e de do da dos das em no na um uma para por com que test teste class main the of and get set".split())
FOLGA_EM_BYTES = 200
FOLGA_EM_LINHAS = 5
BYTES_POR_LINHA_DE_INDICE = 120


@dataclass
class Destino:
    arquivo: str
    blocos: list
    usa: list = field(default_factory=list)

    @property
    def tokens(self):
        return sum(b.tokens for b in self.blocos)


@dataclass
class Plano:
    caminho: str
    destinos: list
    notas: list
    testes: list


def palavras(nome):
    ascii_ = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    return [p.lower() for p in PALAVRAS.findall(ascii_.removeprefix("class "))]


def _cheias(nome):
    return [p for p in palavras(nome) if p not in VAZIAS and not p.isdigit()]


class Grupos:
    def __init__(self, blocos, limite):
        self.blocos = blocos
        self.limite = limite
        self.membros = {i: {i} for i, b in enumerate(blocos) if not b.fica}
        self.de = {i: i for i in self.membros}
        self._usa = {}

    def medida(self, grupos):
        indices = [i for g in grupos for i in self.membros[g]]
        return sum(self.blocos[i].fim - self.blocos[i].inicio for i in indices), sum(self.blocos[i].linhas for i in indices)

    def cabe(self, medida):
        return medida[0] <= self.limite[0] and medida[1] <= self.limite[1]

    def usa(self, g):
        if g not in self._usa:
            self._usa[g] = {self.de[j] for i in self.membros[g] for j in self.blocos[i].usa if j in self.de} - {g}
        return self._usa[g]

    def usuarios(self, g):
        return [u for u in self.membros if g in self.usa(u)]

    def alcanca(self, origem):
        vistos, fila = set(), list(self.usa(origem))
        while fila:
            g = fila.pop()
            if g not in vistos:
                vistos.add(g)
                fila += self.usa(g)
        return vistos

    def fundir(self, a, b):
        for i in self.membros.pop(b):
            self.membros[a].add(i)
            self.de[i] = a
        self._usa.clear()

    def da_circulo(self, a, b):
        return any(destino in self.alcanca(meio) for origem, destino in ((a, b), (b, a))
                   for meio in self.usa(origem) - {destino})

    def juntar(self, a, b):
        if a == b or a not in self.membros or b not in self.membros:
            return False
        if not self.cabe(self.medida([a, b])) or self.da_circulo(a, b):
            return False
        self.fundir(a, b)
        return True

    def juntar_o_inseparavel(self):
        for i, bloco in enumerate(self.blocos):
            for j in bloco.junto:
                if i in self.de and j in self.de and self.de[i] != self.de[j]:
                    self.fundir(self.de[i], self.de[j])
        for g in list(self.membros):
            if g not in self.membros:
                continue
            for outro in [o for o in self.alcanca(g) if o != g and g in self.alcanca(o)]:
                self.fundir(g, outro)

    def juntar_de_um_usuario_so(self):
        mudou = True
        while mudou:
            mudou = False
            for g in list(self.membros):
                usuarios = self.usuarios(g) if g in self.membros else []
                if len(usuarios) == 1:
                    mudou = self.juntar(usuarios[0], g) or mudou

    def juntar_os_comuns(self):
        comuns = [g for g in self.membros if len(self.usuarios(g)) > 1]
        for a, b in combinations(comuns, 2):
            if a in self.membros and b in self.membros and (b in self.usa(a) or a in self.usa(b)):
                self.juntar(a, b)

    def juntar_os_parecidos(self):
        def marcas(g):
            comecos = {(_cheias(self.blocos[i].nome) or [None])[0] for i in self.membros[g]} - {None}
            return comecos, {self.de[j] for i in self.membros[g] for j in self.blocos[i].afim if j in self.de}

        for a, b in combinations(list(self.membros), 2):
            if a in self.membros and b in self.membros:
                (comecos_a, afins_a), (comecos_b, afins_b) = marcas(a), marcas(b)
                if comecos_a & comecos_b or b in afins_a or a in afins_b:
                    self.juntar(a, b)


def _fecho(grupos, g, movidos):
    return ({g} | grupos.alcanca(g)) - movidos


def _resto(grupos, movidos, por_indice):
    fixos = [b for b in grupos.blocos if b.fica]
    fica = grupos.medida([g for g in grupos.membros if g not in movidos])
    return (sum(b.fim - b.inicio for b in fixos) + fica[0] + por_indice * sum(len(grupos.membros[g]) for g in movidos),
            sum(b.linhas for b in fixos) + fica[1])


def escolher(grupos, por_indice):
    movidos = set()
    while not grupos.cabe(_resto(grupos, movidos, por_indice)) and len(movidos) < len(grupos.membros):
        fechos = [_fecho(grupos, g, movidos) for g in grupos.membros if g not in movidos]
        movidos |= max(fechos, key=lambda f: (grupos.medida(f)[0] / len(f), -len(f)))
    for g in sorted(movidos, key=lambda g: grupos.medida([g])):
        sem = movidos - {g}
        if not any(g in grupos.usa(u) for u in sem) and grupos.cabe(_resto(grupos, sem, por_indice)):
            movidos = sem
    return movidos


def juntar_os_pequenos(grupos, movidos):
    for g in sorted(movidos, key=lambda g: grupos.medida([g])):
        if g not in grupos.membros or grupos.medida([g])[0] >= grupos.limite[0] // 4:
            continue
        vizinhos = grupos.usa(g) | set(grupos.usuarios(g))
        outros = sorted((o for o in movidos if o in grupos.membros), key=lambda o: (o not in vizinhos, grupos.medida([o])))
        any(grupos.juntar(o, g) for o in outros)
    return {g for g in movidos if g in grupos.membros}


def em_ordem(grupos, movidos):
    ordem = []
    while len(ordem) < len(movidos):
        prontos = [g for g in movidos if g not in ordem and grupos.usa(g) <= set(ordem)]
        ordem.append(min(prontos, key=lambda g: (len(grupos.usa(g)), grupos.medida([g]), g)))
    return ordem


def _candidatos(blocos, caminho):
    proibidas = set(palavras(posixpath.splitext(posixpath.basename(caminho))[0]))
    total = sum(b.fim - b.inicio for b in blocos)
    classes = sorted((b for b in blocos if b.nome.startswith("class ") and (b.fim - b.inicio) * 3 >= total),
                     key=lambda b: b.inicio - b.fim)
    contagem = Counter(p for b in blocos for p in dict.fromkeys(_cheias(b.nome)) if p not in proibidas)
    comuns = [p for p, _ in contagem.most_common()]
    da_classe = [[p for p in _cheias(b.nome) if p not in proibidas] for b in classes]
    nomes = [p for p in da_classe if p] + [[p] for p in comuns]
    return nomes + [[a, b] for a, b in combinations(comuns[:6], 2)]


def _existe(ctx, caminho):
    return ctx.existe(caminho) or bool(ctx.raiz and (ctx.raiz / caminho).exists())


def _nomear(ctx, caminho, blocos, usados):
    pasta, base = posixpath.split(caminho)
    raiz, extensao = posixpath.splitext(base)
    sep = "-" if extensao.lower() == ".md" else "_"

    def livre(nome):
        vizinhos = [nome] if extensao.lower() == ".md" or nome.startswith("test_") else [nome, "test_" + nome]
        return not any(n in usados or _existe(ctx, posixpath.join(pasta, n)) for n in vizinhos)

    candidatos = _candidatos(blocos, caminho)
    for partes in candidatos:
        nome = raiz + sep + sep.join(partes) + extensao
        if livre(nome):
            return nome
    base_do_numero = sep.join(candidatos[0]) if candidatos else "comum"
    numero = 2
    while not livre(f"{raiz}{sep}{base_do_numero}{sep}{numero}{extensao}"):
        numero += 1
    return f"{raiz}{sep}{base_do_numero}{sep}{numero}{extensao}"


def _limite(ctx, caminho, blocos):
    teto = ctx.limites["tamanho"]
    imports = [b for b in blocos if b.importa]
    linhas = teto["linhas_maximas"] if posixpath.splitext(caminho)[1].lower() == ".py" else float("inf")
    return (teto["bytes_maximos"] - sum(b.fim - b.inicio for b in imports) - FOLGA_EM_BYTES,
            linhas - sum(b.linhas for b in imports) - FOLGA_EM_LINHAS)


def _numero(valor):
    return f"{valor:,}".replace(",", ".")


def _nota_do_que_nao_cabe(nome, bloco):
    partes = ", ".join(f"{nome} ({_numero(t)})" for nome, t in bloco.partes)
    nota = f"{nome} sozinho não cabe no teto ({_numero(bloco.tokens)} tokens)."
    return f"{nota} Partes dele, em tokens: {partes}" if partes else nota


def _nome_do_trecho(bloco, blocos):
    return bloco.nome or f"o trecho da linha {1 + sum(b.linhas for b in blocos if b.inicio < bloco.inicio)}"


def _notas(grupos, destinos):
    notas = []
    for destino in destinos:
        medida = (sum(b.fim - b.inicio for b in destino.blocos if not b.importa),
                  sum(b.linhas for b in destino.blocos if not b.importa))
        if grupos.cabe(medida):
            continue
        grandes = [b for b in destino.blocos if not b.importa and not grupos.cabe((b.fim - b.inicio, b.linhas))]
        notas += [_nota_do_que_nao_cabe(_nome_do_trecho(b, grupos.blocos), b) for b in grandes]
        if not grandes:
            nomes = ", ".join(b.nome for b in destino.blocos if b.nome)
            notas.append(f"{destino.arquivo} continua acima do teto: {nomes} não se separam por aqui.")
    return notas


def _testes(ctx, caminho, destinos):
    pasta, base = posixpath.split(caminho)
    entrada = ctx.arquivos.get(posixpath.join(pasta, "test_" + base))
    dados = ctx.ler(entrada) if entrada and base.endswith(".py") else None
    if dados is None:
        return []
    onde = {nome: d.arquivo for d in destinos[:-1] for b in d.blocos for nome in b.nome.removeprefix("class ").split(", ")}
    try:
        vao = divisao_python.classes_de_teste(dados, onde)
    except (SyntaxError, ValueError):
        return []
    return [f"test_{base}, class {classe} vai para test_{arquivo}" for classe, arquivo in vao]


def planejar(ctx, caminho, blocos):
    grupos = Grupos(blocos, _limite(ctx, caminho, blocos))
    grupos.juntar_o_inseparavel()
    grupos.juntar_de_um_usuario_so()
    grupos.juntar_os_comuns()
    grupos.juntar_os_parecidos()
    por_indice = BYTES_POR_LINHA_DE_INDICE if caminho.lower().endswith(".md") else 0
    movidos = juntar_os_pequenos(grupos, escolher(grupos, por_indice))
    destinos, usados, arquivo_do_grupo = [], set(), {}
    for g in em_ordem(grupos, movidos):
        dele = [blocos[i] for i in sorted(grupos.membros[g])]
        nome = _nomear(ctx, caminho, dele, usados)
        usados.add(nome)
        arquivo_do_grupo[g] = nome
        destinos.append(Destino(nome, dele, sorted(arquivo_do_grupo[u] for u in grupos.usa(g))))
    saidos = {i for g in movidos for i in grupos.membros[g]}
    destinos.append(Destino(posixpath.basename(caminho), [b for i, b in enumerate(blocos) if i not in saidos]))
    return Plano(caminho, destinos, _notas(grupos, destinos), _testes(ctx, caminho, destinos))


def _linhas_da_divisao(plano):
    novos, original = plano.destinos[:-1], plano.destinos[-1]
    largura = max(len(d.arquivo) for d in plano.destinos)
    linhas = ["Divisão sugerida:"]
    for destino in novos:
        nomes = ", ".join(b.nome for b in destino.blocos)
        usa = f" (usa {', '.join(destino.usa)})" if destino.usa else ""
        linhas.append(f"  {destino.arquivo:<{largura}}  {_numero(destino.tokens)} tokens: {nomes}{usa}")
    linhas.append(f"  {original.arquivo:<{largura}}  {_numero(original.tokens)} tokens: fica com o resto")
    linhas.append(f"Mova primeiro: {novos[0].arquivo} (não usa nada do resto)")
    if original.arquivo.lower().endswith(".md"):
        linhas.append(f"Índice para o {original.arquivo}:")
        linhas += [f"  - [{b.nome}]({d.arquivo})" for d in novos for b in d.blocos]
    return linhas


def escrever(plano):
    linhas = _linhas_da_divisao(plano) if len(plano.destinos) > 1 else []
    linhas += [f"Testes: {linha}" for linha in plano.testes] + plano.notas
    return "\n".join(linhas) or None


def propor(ctx, caminho):
    analisar = ANALISADORES.get(posixpath.splitext(caminho)[1].lower())
    entrada = ctx.arquivos.get(caminho)
    dados = ctx.ler(entrada) if analisar and entrada else None
    blocos = analisar(dados) if dados is not None else []
    if not any(b.nome for b in blocos):
        return None
    return escrever(planejar(ctx, caminho, blocos))
