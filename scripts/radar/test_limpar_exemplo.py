import json
import os
import stat
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from scripts.radar.limpar_exemplo import limpar

AGORA = datetime(2026, 7, 31, 12, 0, tzinfo=timezone.utc)


def item(titulo, idade, fuso=timezone.utc):
    data = (AGORA - idade).astimezone(fuso).isoformat()
    return json.dumps({"titulo": titulo, "data": data}, ensure_ascii=False).encode() + b"\n"


class Limpar(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name)
        self.arquivo = self.pasta / "novidades-exemplo.jsonl"

    def gravar(self, *linhas):
        self.arquivo.write_bytes(b"".join(linhas))

    def nomes(self):
        return sorted(p.name for p in self.pasta.iterdir())

    def test_apaga_so_os_velhos_sem_guardar_copia(self):
        novo = item("novo\u2028com separador", timedelta(days=1))
        outro = item("outro", timedelta(days=2))
        self.gravar(item("velho", timedelta(days=40)), novo, item("antigo", timedelta(days=31)), outro)
        self.assertEqual(limpar(self.pasta, 30, AGORA), 2)
        self.assertEqual(self.arquivo.read_bytes(), novo + outro)
        self.assertEqual(self.nomes(), ["novidades-exemplo.jsonl"])

    def test_exatamente_dias_fica_e_um_segundo_a_mais_sai(self):
        limite = item("limite", timedelta(days=30))
        self.gravar(limite, item("passou", timedelta(days=30, seconds=1)))
        self.assertEqual(limpar(self.pasta, 30, AGORA), 1)
        self.assertEqual(self.arquivo.read_bytes(), limite)

    def test_compara_o_instante_em_qualquer_fuso(self):
        fica = item("fica", timedelta(days=1), timezone(timedelta(hours=-12)))
        sai = item("sai", timedelta(days=1, hours=1), timezone(timedelta(hours=14)))
        self.gravar(fica, sai)
        self.assertEqual(limpar(self.pasta, 1, AGORA), 1)
        self.assertEqual(self.arquivo.read_bytes(), fica)

    def test_todos_velhos_deixa_o_arquivo_vazio(self):
        self.gravar(item("velho", timedelta(days=9)))
        self.assertEqual(limpar(self.pasta, 1, AGORA), 1)
        self.assertEqual(self.arquivo.read_bytes(), b"")

    def test_dias_menor_que_um_levanta_e_nao_mexe(self):
        conteudo = item("velho", timedelta(days=9))
        self.gravar(conteudo)
        for dias in (0, -1, 0.5):
            with self.subTest(dias=dias), self.assertRaises(ValueError):
                limpar(self.pasta, dias, AGORA)
        self.assertEqual(self.arquivo.read_bytes(), conteudo)

    def test_sem_arquivo_devolve_zero_e_nao_cria_nada(self):
        self.assertEqual(limpar(self.pasta, 30, AGORA), 0)
        self.assertEqual(self.nomes(), [])

    def test_linha_ilegivel_levanta_e_nao_apaga_nada(self):
        conteudo = item("velho", timedelta(days=9)) + b"{quebrada\n"
        self.gravar(conteudo)
        with self.assertRaises(ValueError):
            limpar(self.pasta, 1, AGORA)
        self.assertEqual(self.arquivo.read_bytes(), conteudo)

    def test_falha_na_troca_mantem_o_original_e_nao_deixa_sobra(self):
        conteudo = item("velho", timedelta(days=9))
        self.gravar(conteudo)
        with mock.patch("os.replace", side_effect=OSError), self.assertRaises(OSError):
            limpar(self.pasta, 1, AGORA)
        self.assertEqual(self.arquivo.read_bytes(), conteudo)
        self.assertEqual(self.nomes(), ["novidades-exemplo.jsonl"])

    def test_mantem_a_permissao_do_arquivo(self):
        self.gravar(item("velho", timedelta(days=9)))
        os.chmod(self.arquivo, 0o644)
        limpar(self.pasta, 1, AGORA)
        self.assertEqual(stat.S_IMODE(self.arquivo.stat().st_mode), 0o644)


if __name__ == "__main__":
    unittest.main()
