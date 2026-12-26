import fcntl
import json
import tempfile
import unittest
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from scripts.coletor import guarda
from scripts.radar.limpar_exemplo import limpar

AGORA = datetime(2030, 5, 10, 12, 0, tzinfo=UTC)
FORTALEZA = timezone(timedelta(hours=-3))


def linha(ident, data):
    return json.dumps({"id": ident, "data": data}, ensure_ascii=False) + "\n"


def com_idade(ident, fuso=UTC, **idade):
    return linha(ident, (AGORA - timedelta(**idade)).astimezone(fuso).isoformat())


class LimparExemplo(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name) / "radar"
        self.arquivo = self.pasta / "novidades-exemplo.jsonl"

    def gravar(self, *linhas):
        self.pasta.mkdir(exist_ok=True)
        self.arquivo.write_bytes("".join(linhas).encode())

    def conferir(self, *linhas):
        self.assertEqual(self.arquivo.read_bytes().decode(), "".join(linhas))

    def test_apaga_os_velhos_e_devolve_quantos(self):
        novo = com_idade("novo", days=1)
        self.gravar(com_idade("a", days=8), novo, com_idade("b", days=30))
        self.assertEqual(limpar(self.pasta, 7, AGORA), 2)
        self.conferir(novo)

    def test_exatamente_no_limite_fica_e_um_segundo_a_mais_sai(self):
        for fuso in (UTC, FORTALEZA):
            with self.subTest(fuso=fuso):
                no_limite = com_idade("limite", fuso, days=7)
                self.gravar(no_limite, com_idade("passou", fuso, days=7, seconds=1))
                self.assertEqual(limpar(self.pasta, 7, AGORA), 1)
                self.conferir(no_limite)

    def test_troca_de_horario_de_verao_nao_muda_o_prazo(self):
        for agora in (AGORA.replace(month=3, day=12), AGORA.replace(month=11, day=6)):
            with self.subTest(agora=agora):
                no_limite = linha("limite", (agora - timedelta(days=7)).isoformat())
                passou = linha("passou", (agora - timedelta(days=7, seconds=1)).isoformat())
                self.gravar(no_limite, passou)
                self.assertEqual(limpar(self.pasta, 7, agora.astimezone(ZoneInfo("America/New_York"))), 1)
                self.conferir(no_limite)

    def test_nao_guarda_copia_do_apagado(self):
        self.gravar(com_idade("velho", days=8))
        self.assertEqual(limpar(self.pasta, 7, AGORA), 1)
        self.conferir()
        self.assertEqual({item.name for item in self.pasta.iterdir()}, {self.arquivo.name, ".tranca"})
        self.assertEqual((self.pasta / ".tranca").read_bytes(), b"")

    def test_troca_com_a_tranca_da_pasta(self):
        self.gravar(com_idade("velho", days=8))
        trocar = guarda.trocar

        def conferir_tranca(*partes):
            with open(self.pasta / ".tranca") as outra, self.assertRaises(BlockingIOError):
                fcntl.flock(outra, fcntl.LOCK_EX | fcntl.LOCK_NB)
            trocar(*partes)

        with mock.patch.object(guarda, "trocar", side_effect=conferir_tranca) as troca:
            self.assertEqual(limpar(self.pasta, 7, AGORA), 1)
        troca.assert_called_once()

    def test_sem_item_velho_nada_muda(self):
        novo = com_idade("novo", days=1)
        self.gravar(novo)
        self.assertEqual(limpar(self.pasta, 7, AGORA), 0)
        self.conferir(novo)

    def test_sem_arquivo_devolve_zero_e_nao_cria_nada(self):
        self.assertEqual(limpar(self.pasta, 7, AGORA), 0)
        self.assertFalse(self.pasta.exists())

    def test_dias_menor_que_um_recusa_e_o_arquivo_fica_igual(self):
        velho = com_idade("velho", days=30)
        self.gravar(velho)
        for dias in (0, -1):
            with self.subTest(dias=dias):
                with self.assertRaises(ValueError):
                    limpar(self.pasta, dias, AGORA)
                self.conferir(velho)

    def test_um_dia_e_o_menor_prazo_aceito(self):
        no_limite = com_idade("limite", days=1)
        self.gravar(no_limite, com_idade("passou", days=1, seconds=1))
        self.assertEqual(limpar(self.pasta, 1, AGORA), 1)
        self.conferir(no_limite)

    def test_linha_sem_data_com_fuso_fica(self):
        sem_data = ["quebrada\n", "[]\n", "{}\n", linha("nula", None), linha("ruim", "ontem"),
                    linha("sem fuso", "2020-01-01T00:00:00")]
        self.gravar(*sem_data, com_idade("velho", days=8))
        self.assertEqual(limpar(self.pasta, 7, AGORA), 1)
        self.conferir(*sem_data)

    def test_linha_cortada_no_meio_da_letra_fica_e_nao_trava(self):
        cortada = '{"texto": "amanhã'.encode()[:-1] + b"\n"
        self.pasta.mkdir()
        self.arquivo.write_bytes(cortada + com_idade("velho", days=8).encode())
        self.assertEqual(limpar(self.pasta, 7, AGORA), 1)
        self.assertEqual(self.arquivo.read_bytes(), cortada)

    def test_marca_de_utf8_no_comeco_nao_salva_o_item_velho(self):
        novo = com_idade("novo", days=1)
        self.gravar("\ufeff" + com_idade("velho", days=8), novo)
        self.assertEqual(limpar(self.pasta, 7, AGORA), 1)
        self.conferir(novo)

    def test_separador_unicode_no_texto_nao_parte_o_item(self):
        novo = com_idade("um\u2028dois", days=1)
        self.gravar(com_idade("tres\u2028quatro", days=8), novo)
        self.assertEqual(limpar(self.pasta, 7, AGORA), 1)
        self.conferir(novo)


if __name__ == "__main__":
    unittest.main()
