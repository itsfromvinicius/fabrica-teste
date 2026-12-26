import time
import urllib.error
import urllib.request
import urllib.robotparser
import zlib
from urllib.parse import urlsplit

AGENTE = "home-radar/1.0 (leitura publica)"
TETO = 12_000_000
PRAZO = 30


class Falhou(RuntimeError):
    def __init__(self, motivo, espera=0):
        super().__init__(motivo)
        self.espera = espera


def _abrir(pedido):
    with urllib.request.urlopen(pedido, timeout=PRAZO) as resposta:
        corpo = resposta.read(TETO + 1)
        cabecalhos = {nome.lower(): valor for nome, valor in resposta.headers.items()}
    if cabecalhos.get("content-encoding") == "gzip":
        corpo = zlib.decompressobj(wbits=31).decompress(corpo, TETO + 1)
    if len(corpo) > TETO:
        raise Falhou("resposta grande demais")
    return corpo.decode("utf-8", "replace"), cabecalhos


def baixar(url, guardado=None):
    cabecalhos = {"User-Agent": AGENTE, "Accept-Encoding": "gzip", **(guardado or {})}
    try:
        corpo, voltou = _abrir(urllib.request.Request(url, headers=cabecalhos))
    except urllib.error.HTTPError as erro:
        if erro.code == 304:
            return None, guardado or {}
        depois = erro.headers.get("Retry-After", "")
        espera = max(int(depois) if depois.isdigit() else 0, 3600) if erro.code in (403, 429, 503) else 0
        raise Falhou(f"HTTP {erro.code}", espera) from None
    except (OSError, zlib.error) as erro:
        raise Falhou(type(erro).__name__) from None
    condicao = {}
    if "etag" in voltou:
        condicao["If-None-Match"] = voltou["etag"]
    if "last-modified" in voltou:
        condicao["If-Modified-Since"] = voltou["last-modified"]
    return corpo, condicao


def permitido(url, guardados, baixar=baixar):
    partes = urlsplit(url)
    base = f"{partes.scheme}://{partes.netloc}"
    visto = guardados.get(base)
    if not visto or time.time() - visto["em"] > 86400:
        try:
            texto = baixar(f"{base}/robots.txt")[0]
        except Falhou as erro:
            if not str(erro).startswith("HTTP 4"):
                raise Falhou(f"robots.txt não respondeu ({erro})", erro.espera) from None
            texto = ""
        visto = guardados[base] = {"em": time.time(), "texto": texto}
    regras = urllib.robotparser.RobotFileParser()
    regras.parse(visto["texto"].splitlines())
    return regras.can_fetch(AGENTE, url)
