import ctypes
import json
import os
import platform
import struct
import sys
from pathlib import Path

SISTEMA = ("/usr", "/lib", "/lib64", "/bin", "/etc/ssl", "/etc/ca-certificates", "/etc/ld.so.cache", "/etc/hosts", "/etc/nsswitch.conf", "/etc/resolv.conf", "/etc/localtime", "/proc/self", "/proc/sys", "/proc/meminfo", "/proc/cpuinfo", "/proc/stat")
EXECUTAR, ESCREVER, LER, LISTAR, TRUNCAR = 1, 2, 4, 8, 1 << 14
TUDO_EM_ARQUIVOS = (1 << 15) - 1
SO_DE_ARQUIVO = EXECUTAR | ESCREVER | LER | TRUNCAR
ABRIR_PORTA, CONECTAR = 1, 2
PORTA_SORTEADA = 0
TUDO = 0xFFFFFFFF
SEM_AS_OPCOES = TUDO & ~(0x800 | 0x80000)
ABERTURA_RAPIDA = 0x20000000
NEGADAS = {
    "ver ou mexer em outro processo": (101, 310, 311, 312, 438, 440, 256, 279),
    "sinal": (62, 200, 129, 297, 424),
    "prioridade de outro": (141, 142, 144, 314, 251),
    "io_uring": (425, 426, 427),
    "memória e filas comuns": (29, 30, 31, 64, 65, 66, 67, 68, 69, 70, 71, 220, 240, 241),
    "chaveiro do kernel": (248, 249, 250),
}
SETSOCKOPT, FCNTL, IOCTL = 54, 72, 16
MENOS = {SETSOCKOPT: (2, (23, 30)), FCNTL: (1, (8, 10, 15)), IOCTL: (1, (0x8901, 0x8902))}
SOCKET, SOCKETPAIR, SENDTO, SENDMSG, SENDMMSG, TGKILL, PRLIMIT, AFINIDADE = 41, 53, 44, 46, 307, 234, 302, 203
SO_COM = {
    SOCKET: ((0, TUDO, (2, 10)), (1, SEM_AS_OPCOES, (1,)), (2, TUDO, (0, 6))),
    SOCKETPAIR: ((0, TUDO, (1,)), (1, SEM_AS_OPCOES, (1,))),
    SENDTO: ((3, ABERTURA_RAPIDA, (0,)),),
    SENDMSG: ((2, ABERTURA_RAPIDA, (0,)),),
    SENDMMSG: ((3, ABERTURA_RAPIDA, (0,)),),
    TGKILL: ((2, TUDO, (0, 23)),),
    PRLIMIT: ((0, TUDO, (0,)),),
    AFINIDADE: ((0, TUDO, (0,)),),
}


class Bpf(ctypes.Structure):
    _fields_ = [("codigo", ctypes.c_uint16), ("sim", ctypes.c_uint8), ("nao", ctypes.c_uint8), ("k", ctypes.c_uint32)]


class Programa(ctypes.Structure):
    _fields_ = [("tamanho", ctypes.c_uint16), ("linhas", ctypes.POINTER(Bpf))]


def _conferir(retorno, o_que):
    if retorno < 0:
        raise OSError(ctypes.get_errno(), f"não consegui travar: {o_que}")
    return retorno


def _regra(libc, conjunto, caminho, direitos):
    try:
        descritor = os.open(caminho, os.O_PATH | os.O_CLOEXEC)
    except FileNotFoundError:
        return
    if not Path(caminho).is_dir():
        direitos &= SO_DE_ARQUIVO
    dados = ctypes.create_string_buffer(struct.pack("=Qi", direitos, descritor))
    _conferir(libc.syscall(445, conjunto, 1, dados, 0), caminho)
    os.close(descritor)


def _travar_arquivos_e_portas(libc, ler, escrever, porta):
    if _conferir(libc.syscall(444, None, 0, 1), "Landlock") < 4:
        raise OSError("este kernel não limita a rede pelo Landlock")
    atributo = ctypes.create_string_buffer(struct.pack("=QQ", TUDO_EM_ARQUIVOS, ABRIR_PORTA | CONECTAR))
    conjunto = _conferir(libc.syscall(444, atributo, 16, 0), "conjunto de regras")
    for caminho in (*SISTEMA, *ler):
        _regra(libc, conjunto, caminho, EXECUTAR | LER | LISTAR)
    for caminho in (*escrever, "/dev/null"):
        _regra(libc, conjunto, caminho, TUDO_EM_ARQUIVOS)
    _regra(libc, conjunto, "/dev/urandom", LER)
    for direito, numero in ((ABRIR_PORTA, PORTA_SORTEADA), (CONECTAR, porta)):
        dados = ctypes.create_string_buffer(struct.pack("=QQ", direito, numero))
        _conferir(libc.syscall(445, conjunto, 2, dados, 0), "porta")
    _conferir(libc.syscall(446, conjunto, 0), "aplicar")


def _filtro():
    carregar, igual, maior_ou_igual, e_bits, devolver = 0x20, 0x15, 0x35, 0x54, 0x06
    liberar, negar, matar = (devolver, 0, 0, 0x7FFF0000), (devolver, 0, 0, 0x00050000 | 1), (devolver, 0, 0, 0x80000000)
    linhas = [(carregar, 0, 0, 4), (igual, 1, 0, 0xC000003E), matar, (carregar, 0, 0, 0)]
    linhas += [(maior_ou_igual, 0, 1, 0x40000000), negar]
    for proibida in (numero for numeros in NEGADAS.values() for numero in numeros):
        linhas += [(igual, 0, 1, proibida), negar]
    for chamada, (argumento, recusados) in MENOS.items():
        corpo = [(carregar, 0, 0, 16 + 8 * argumento)]
        for valor in recusados:
            corpo += [(igual, 0, 1, valor), negar]
        linhas += [(igual, 0, len(corpo) + 1, chamada), *corpo, liberar]
    for chamada, condicoes in SO_COM.items():
        corpo = []
        for argumento, mascara, aceitos in condicoes:
            corpo += [(carregar, 0, 0, 16 + 8 * argumento), (e_bits, 0, 0, mascara)]
            corpo += [(igual, len(aceitos) - n, 0, valor) for n, valor in enumerate(aceitos)]
            corpo.append(negar)
        linhas += [(igual, 0, len(corpo) + 1, chamada), *corpo, liberar]
    linhas.append(liberar)
    return (Bpf * len(linhas))(*(Bpf(*linha) for linha in linhas))


def trancar(ler, escrever, porta):
    if platform.machine() != "x86_64":
        raise OSError("isolamento só feito para x86_64")
    libc = ctypes.CDLL(None, use_errno=True)
    _conferir(libc.prctl(38, 1, 0, 0, 0), "no_new_privs")
    _travar_arquivos_e_portas(libc, ler, escrever, porta)
    linhas = _filtro()
    _conferir(libc.prctl(22, 2, ctypes.byref(Programa(len(linhas), linhas))), "seccomp")


def main(argumentos):
    regras = json.loads(argumentos[0])
    trancar(regras["ler"], regras["escrever"], regras["porta"])
    os.execv(argumentos[1], argumentos[1:])


if __name__ == "__main__":
    main(sys.argv[1:])
