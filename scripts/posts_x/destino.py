import subprocess
from pathlib import Path

from scripts.posts_x import fila

NOME = "DESTINO-vps"
PARADO = "PARADO-vps"
SIMULADO = "robo-vps-simulado"
CODIGO = Path(__file__).resolve().parent / "robo_vps"
CASA = Path.home() / "video-dados" / "robo-vps"
SESSAO_CAIU = "a sessão do X na VPS caiu: é preciso entrar de novo"
ROBO_PARADO = "o robô da VPS está parado"
PC = "pc"
VPS = "vps"
LIMITE_DA_CHAMADA = {PC: 360, VPS: 900}
FRASES = {
    PC: {
        "reservado": "PC ligado e desbloqueado nessa hora",
        "largue": "Largue o mouse: o robô começa depois de 1 min parado",
        "fazendo": "Montando no seu PC, costuma levar uns 3 min",
        "esperando": "Esperando o seu PC",
        "desistiu_marcado": "o seu PC não ficou pronto em 20 minutos",
        "desistiu": "o PC não ficou parado em 10 minutos",
        "caiu": "o robô caiu antes de chegar ao seu PC",
        "robo": "ROBÔ do PC",
        "nao_pronto": "o PC não está pronto",
    },
    VPS: {
        "reservado": "Sai pela VPS, sem precisar do seu PC",
        "largue": "O robô da VPS está começando",
        "fazendo": "Montando na VPS, costuma levar 1 min",
        "esperando": "Esperando a VPS",
        "desistiu_marcado": "a VPS não ficou pronta em 20 minutos",
        "desistiu": "a VPS não ficou pronta em 10 minutos",
        "caiu": "o robô caiu antes de abrir o X",
        "robo": "ROBÔ da VPS",
        "nao_pronto": "a VPS não está pronta",
    },
}


def vps(pasta):
    return (pasta / NOME).exists()


def agora(pasta):
    return VPS if vps(pasta) else PC


def frase(ficha, nome):
    return FRASES[ficha.get("onde", PC)][nome]


def pede_alguem(motivo):
    return motivo == SESSAO_CAIU or motivo.startswith(ROBO_PARADO)


def entrada(motivo):
    if motivo.startswith(ROBO_PARADO):
        return f". Depois de olhar o X, apague {fila.PASTA / PARADO} para ele voltar"
    if SESSAO_CAIU not in motivo:
        return ""
    arquivo = CASA / "entrada.txt"
    link = arquivo.read_text(encoding="utf-8").strip() if arquivo.exists() else "o link da página de entrada"
    return f". Ligue a página com {CASA / 'login.sh'} ligar e mande a ele: {link}"


def robo(pasta):
    return CODIGO if pasta.resolve() == fila.PASTA.resolve() else pasta / SIMULADO


def estado_do_chrome():
    try:
        feito = subprocess.run([str(CASA / "login.sh"), "estado"], capture_output=True, text=True, timeout=30, check=True)
    except (OSError, subprocess.SubprocessError):
        return {}
    return dict(linha.split(": ", 1) for linha in feito.stdout.splitlines() if ": " in linha)


def motivo(pasta):
    if (pasta / PARADO).exists():
        return f"{ROBO_PARADO}: {(pasta / PARADO).read_text(encoding='utf-8').strip()}"
    estado = estado_do_chrome()
    if estado.get("chrome") != "active":
        return "o Chrome da VPS está desligado"
    if estado.get("página") == "active":
        return "a página de login da VPS está ligada"
    return "" if estado.get("logado no X") == "sim" else SESSAO_CAIU
