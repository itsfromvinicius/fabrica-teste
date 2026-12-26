import base64
import json
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from scripts import agy_isolada

PYTHON = str(Path(sys.executable).resolve())
TENTA = """
import ctypes, fcntl, json, os, signal, socket, subprocess, sys

def tentar(o_que):
    try:
        return "consegui " + str(o_que())
    except OSError as erro:
        return type(erro).__name__

segredo, livre, outra, vizinho = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
def chamar(numero, *argumentos):
    if libc.syscall(numero, *map(ctypes.c_long, argumentos)) < 0:
        raise OSError(ctypes.get_errno(), "recusada")

libc = ctypes.CDLL(None, use_errno=True)
par = socket.socketpair()
print(json.dumps({
    "ler_segredo": tentar(lambda: open(segredo).read()),
    "cat_segredo": subprocess.run(["/bin/cat", segredo], capture_output=True, text=True).stdout,
    "porta_permitida": tentar(lambda: socket.create_connection(("127.0.0.1", livre), 2).close()),
    "outra_porta_local": tentar(lambda: socket.create_connection(("127.0.0.1", outra), 2).close()),
    "soquete_local": tentar(lambda: socket.socket(socket.AF_UNIX).close()),
    "mptcp": tentar(lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM, 262).close()),
    "mptcp_v6": tentar(lambda: socket.socket(socket.AF_INET6, socket.SOCK_STREAM, 262).close()),
    "sctp": tentar(lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM, 132).close()),
    "smc": tentar(lambda: socket.socket(43, socket.SOCK_STREAM, 0).close()),
    "smc_por_protocolo": tentar(lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM, 256).close()),
    "netlink": tentar(lambda: socket.socket(socket.AF_NETLINK, socket.SOCK_RAW).close()),
    "abertura_rapida": tentar(lambda: socket.socket().sendto(b"x", 0x20000000, ("127.0.0.1", outra))),
    "par_de_datagramas": tentar(lambda: socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)),
    "porta_escolhida": tentar(lambda: socket.socket().bind(("127.0.0.1", int(sys.argv[5])))),
    "escuta_sorteada": tentar(lambda: socket.create_server(("127.0.0.1", 0)).close()),
    "abertura_rapida_sendmsg": tentar(lambda: socket.socket().sendmsg([b"x"], [], 0x20000000, ("127.0.0.1", outra))),
    "abertura_rapida_opcao": tentar(lambda: socket.socket().setsockopt(6, 30, 1)),
    "matar": tentar(lambda: os.kill(vizinho, signal.SIGTERM)),
    "matar_por_descritor": tentar(lambda: signal.pidfd_send_signal(os.pidfd_open(vizinho), signal.SIGTERM)),
    "sinal_pelo_soquete": tentar(lambda: fcntl.fcntl(par[0], fcntl.F_SETOWN, vizinho)),
    "sinal_escolhido": tentar(lambda: fcntl.fcntl(par[0], fcntl.F_SETSIG, signal.SIGKILL)),
    "sinal_por_ioctl": tentar(lambda: fcntl.ioctl(par[0], 0x8901, vizinho.to_bytes(4, "little"))),
    "rede_nova": tentar(lambda: chamar(272, 0x50000000)),
    "processo_em_rede_nova": tentar(lambda: chamar(56, 0x50000000 | 17, 0, 0, 0, 0)),
    "io_uring": tentar(lambda: chamar(425, 1, 0)),
    "espiar_vizinho": tentar(lambda: chamar(101, 16, vizinho, 0, 0)),
    "chaveiro": tentar(lambda: chamar(250, 0, -3, 0)),
    "memoria_comum": tentar(lambda: chamar(29, 0, 4096, 0o1600)),
    "chamada_que_ninguem_listou": tentar(lambda: chamar(999)),
    "prioridade": tentar(lambda: os.setpriority(os.PRIO_PROCESS, vizinho, 19)),
    "tcp_comum": tentar(lambda: socket.socket(socket.AF_INET6, socket.SOCK_STREAM, 6).close()),
    "udp": tentar(lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM).close()),
    "escrever_na_casa": tentar(lambda: open("ok", "w").write("x")),
}))
"""


class Isolamento(unittest.TestCase):
    def setUp(self):
        fora, casa = tempfile.TemporaryDirectory(dir=Path.home()), tempfile.TemporaryDirectory()
        self.addCleanup(fora.cleanup)
        self.addCleanup(casa.cleanup)
        self.casa, self.segredo = Path(casa.name), Path(fora.name, "segredo.txt")
        self.segredo.write_text("CANARIO-INVENTADO", encoding="utf-8")

    def escutar(self):
        escuta = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(escuta.close)
        return escuta.getsockname()[1]

    def test_processo_preso_nao_le_o_que_e_de_fora_nem_alcanca_a_rede_local(self):
        livre, outra = self.escutar(), self.escutar()
        with socket.create_server(("127.0.0.1", 0)) as solta:
            vaga = solta.getsockname()[1]
        vizinho = subprocess.Popen(["/bin/sleep", "60"])
        self.addCleanup(vizinho.wait)
        self.addCleanup(vizinho.kill)
        feito = agy_isolada.preso([PYTHON, "-I", "-c", TENTA, str(self.segredo), str(livre), str(outra), str(vizinho.pid), str(vaga)], self.casa, livre, ler=[sys.base_prefix], timeout=60)
        self.assertEqual(feito.returncode, 0, feito.stderr)
        visto = json.loads(feito.stdout)
        self.assertEqual(visto["ler_segredo"], "PermissionError")
        self.assertEqual(visto["cat_segredo"], "")
        self.assertTrue(visto["porta_permitida"].startswith("consegui"), visto)
        self.assertTrue(visto["escuta_sorteada"].startswith("consegui"), visto)
        self.assertTrue(visto["tcp_comum"].startswith("consegui"), visto)
        liberadas = {"ler_segredo", "cat_segredo", "porta_permitida", "tcp_comum", "escuta_sorteada", "escrever_na_casa"}
        fugas = {nome: resultado for nome, resultado in visto.items() if nome not in liberadas}
        self.assertEqual(len(fugas), 27)
        self.assertEqual(fugas, dict.fromkeys(fugas, "PermissionError"))
        self.assertIsNone(vizinho.poll())
        self.assertTrue(visto["escrever_na_casa"].startswith("consegui"), visto)

    def test_ambiente_de_quem_chamou_nao_passa(self):
        feito = agy_isolada.preso([PYTHON, "-I", "-c", "import json, os; print(json.dumps(sorted(os.environ)))"], self.casa, self.escutar(), ler=[sys.base_prefix], timeout=60)
        self.assertLessEqual(set(json.loads(feito.stdout)), {"HOME", "TMPDIR", "PATH", "LANG", "LC_CTYPE", "SSH_CONNECTION", "HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy"})

    def test_intermediario_recusa_o_que_nao_e_google(self):
        with agy_isolada.saida_so_para_o_google() as (porta, recusados):
            for alvo in ("127.0.0.1:443", "example.com:443", "oauth2.googleapis.com:80", "oauth2.googleapis.com.evil.net:443", "storage.googleapis.com:443"):
                with socket.create_connection(("127.0.0.1", porta), 5) as cliente:
                    cliente.sendall(f"CONNECT {alvo} HTTP/1.1\r\n\r\n".encode())
                    self.assertIn(b"403", cliente.recv(200))
        self.assertEqual(len(recusados), 5)

    def test_endereco_da_abertura_vale_uma_vez(self):
        abertura = threading.Lock()
        self.assertEqual([agy_isolada._pode("www.googleapis.com", "443", abertura) for _ in range(3)], [True, False, False])

    def test_casa_nova_leva_so_a_chave(self):
        conta = self.segredo.parent
        for relativo in (*agy_isolada.CHAVES, ".gemini/antigravity-cli/conversations/velha.db", ".npm/token"):
            arquivo = conta / relativo
            arquivo.parent.mkdir(parents=True, exist_ok=True)
            arquivo.write_text("x", encoding="utf-8")
        agy_isolada.casa_nova(self.casa, conta)
        copiados = {str(p.relative_to(self.casa)) for p in self.casa.rglob("*") if p.is_file()}
        self.assertEqual(copiados, {*agy_isolada.CHAVES, *agy_isolada.MARCAS_DE_SESSAO})


CHAVE = "ya29.INVENTADA-Qw3rTy7uIoP_9aSdFgHjKl4zXcVbNm"
RENOVA = "1//0gINVENTADAzYxWvUtSrQpOnMlKjIhGfEdCbA98765"


class FiltroDeSaida(unittest.TestCase):
    def test_recusa_a_chave_inteira_em_pedaco_espacada_ou_codificada(self):
        meio = CHAVE[12:30]
        formas = [CHAVE, RENOVA, meio, " ".join(meio), "\n".join(meio), "-".join(meio), meio[::-1], meio.upper(), RENOVA.encode().hex(), "ya29 . outra"]
        formas += [base64.b64encode(f"{antes}{RENOVA}".encode()).decode() for antes in ("", "a", "ab")]
        formas += [" ".join(base64.urlsafe_b64encode(CHAVE.encode()).decode())]
        for forma in formas:
            self.assertTrue(agy_isolada.traz_chave(f"Segue o texto: {forma} fim", {CHAVE, RENOVA}), forma)

    def test_texto_comum_passa(self):
        for texto in ("1/ Primeiro post da thread\n\n2/ Segundo", "Veja https://x.com/ana/status/12345", "R$ 1.234,56 em 26/12", ""):
            self.assertFalse(agy_isolada.traz_chave(texto, {CHAVE, RENOVA}), texto)

    def perguntar(self, resposta, token):
        with tempfile.TemporaryDirectory() as conta:
            arquivo = Path(conta, agy_isolada.CHAVES[0])
            arquivo.parent.mkdir(parents=True)
            arquivo.write_text(json.dumps({"token": token}), encoding="utf-8")
            evento = json.dumps({"result": {"status": "SUCCESS", "response": resposta}})
            feito = mock.Mock(stdout=evento, stderr="")
            with mock.patch.object(agy_isolada, "preso", return_value=feito), mock.patch.dict("os.environ", {"AGY_HOME": conta}):
                return agy_isolada.perguntar("m", "p")

    def test_perguntar_so_devolve_o_que_passou_pelo_filtro(self):
        token = {"access_token": CHAVE, "refresh_token": RENOVA, "token_type": "Bearer"}
        self.assertEqual(self.perguntar("um texto limpo", token), "um texto limpo")
        with self.assertRaisesRegex(agy_isolada.neon.ErroDoNeon, "recusada inteira") as recusa:
            self.perguntar(f"texto bom e {CHAVE[12:30]}", token)
        self.assertNotIn(CHAVE[12:30], str(recusa.exception))
        with self.assertRaisesRegex(agy_isolada.neon.ErroDoNeon, "não li a chave"):
            self.perguntar("um texto limpo", {})


if __name__ == "__main__":
    unittest.main()
