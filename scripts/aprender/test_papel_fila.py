import contextlib
import io
import os
from unittest import mock

from scripts import agy_contas
from scripts.aprender import papel
from scripts.aprender.test_papel import ComCaderno
from scripts.video.escrita import neon

POSTS = "posts/revisar/posts.json"


def post(numero, estado="aprovado"):
    return {"id": numero, "estado": estado, "versoes": [{"n": 1, "texto": "x", "imagem": ""}], "comentarios": []}


class Fila(ComCaderno):
    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.dict(os.environ, {papel.vaga.VARIAVEL: str(self.videos / "vagas")}))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))

    def estados(self, **estados):
        self.escrever(self.pasta / POSTS, {"posts": [post(numero, estado) for numero, estado in estados.items()]})

    def test_a_prioridade_vem_do_estado_do_post_e_o_teste_vem_por_ultimo(self):
        self.estados(forno="mudando", pao="aprovado")
        with mock.patch.object(neon, "perguntar", return_value="ok") as chamada:
            for numero in ("forno", "pao"):
                papel.perguntar("escritor", lambda: "p", (self.pasta, numero))
            self.estados(forno="aprovado")
            papel.perguntar("escritor", lambda: "p", (self.pasta, "forno"), teste=True)
        self.assertEqual(
            [c.args[3][0] for c in chamada.call_args_list], [papel.vaga.NOTA, papel.vaga.NORMAL, papel.vaga.TESTE]
        )

    def test_o_teste_nao_chama_enquanto_houver_nota_esperando_nem_sem_ler_os_posts(self):
        self.estados(pao="mudando")
        with (
            mock.patch.object(neon, "perguntar", return_value="ok") as chamada,
            mock.patch.object(
                papel.time,
                "sleep",
                side_effect=lambda _: self.assertEqual(chamada.call_count, 0) or self.estados(pao="aprovado"),
            ) as dormir,
        ):
            self.assertEqual(papel.perguntar("escritor", lambda: "p", (self.pasta, "forno"), teste=True), "ok")
        self.assertEqual((dormir.call_count, chamada.call_count), (1, 1))
        (self.pasta / POSTS).write_text("{torto", encoding="utf-8")
        with mock.patch.object(neon, "perguntar") as chamada, self.assertRaises(papel.ErroDoPapel):
            papel.perguntar("escritor", lambda: "p", (self.pasta, "forno"), teste=True)
        chamada.assert_not_called()

    def test_a_nota_que_chega_com_o_teste_na_fila_o_segura_antes_da_chamada(self):
        self.estados(pao="aprovado")

        def chega_a_nota():
            self.estados(pao="mudando")
            return "p"

        with (
            mock.patch.object(agy_contas, "executar", return_value=("ok", "")) as executar,
            mock.patch.object(papel.time, "sleep", autospec=True) as dormir,
        ):
            dormir.side_effect = lambda _: self.assertEqual(executar.call_count, 0) or self.estados(pao="aprovado")
            montados = iter([chega_a_nota, lambda: "p"])
            papel.perguntar("escritor", lambda: next(montados)(), (self.pasta, "forno"), teste=True)
        self.assertEqual((dormir.call_count, executar.call_count), (1, 1))

    def test_sem_cota_solta_a_vaga_a_nota_passa_e_volta_sozinho_com_o_pedido_de_novo(self):
        self.estados(forno="aprovado", pao="mudando")
        montados, pedidos, respostas = [], [], [agy_contas.SemCota("volta 20:04"), ("da nota", ""), ("do novo", "")]

        def executar(tentar, fixa=None):
            resposta = respostas.pop(0)
            if isinstance(resposta, Exception):
                raise resposta
            return resposta

        def enquanto_espera(_):
            pedidos.append(papel.perguntar("escritor", lambda: "nota", (self.pasta, "pao")))

        with (
            mock.patch.object(agy_contas, "executar", side_effect=executar),
            mock.patch.object(papel.time, "sleep", side_effect=enquanto_espera) as dormir,
            mock.patch.object(neon, "perguntar", wraps=neon.perguntar) as chamada,
        ):
            pedidos.append(papel.perguntar("escritor", lambda: montados.append(1) or "novo", (self.pasta, "forno")))
        self.assertEqual((pedidos, dormir.call_count, len(montados)), (["da nota", "do novo"], 1, 2))
        self.assertEqual({c.args[0] for c in chamada.call_args_list}, {neon.MODELO})
