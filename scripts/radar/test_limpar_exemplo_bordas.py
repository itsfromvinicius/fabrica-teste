import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.radar.limpar_exemplo import limpar

NOVA_YORK = ZoneInfo("America/New_York")


def item(agora, idade):
    data = agora.astimezone(timezone.utc) - idade
    return json.dumps({"data": data.isoformat()}).encode() + b"\n"


class Bordas(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name)
        self.arquivo = self.pasta / "novidades-exemplo.jsonl"

    def test_mudanca_de_horario_de_verao_nao_muda_a_idade(self):
        for agora in (
            datetime(2026, 3, 8, 12, 0, tzinfo=NOVA_YORK),
            datetime(2026, 11, 1, 12, 0, tzinfo=NOVA_YORK),
        ):
            with self.subTest(agora=agora):
                fica = item(agora, timedelta(days=1))
                self.arquivo.write_bytes(fica + item(agora, timedelta(days=1, seconds=1)))
                self.assertEqual(limpar(self.pasta, 1, agora), 1)
                self.assertEqual(self.arquivo.read_bytes(), fica)

    def test_atalho_apaga_do_arquivo_de_verdade(self):
        agora = datetime(2026, 7, 31, tzinfo=timezone.utc)
        verdadeiro = self.pasta / "verdadeiro.jsonl"
        verdadeiro.write_bytes(item(agora, timedelta(days=9)))
        self.arquivo.symlink_to(verdadeiro)
        self.assertEqual(limpar(self.pasta, 1, agora), 1)
        self.assertEqual(verdadeiro.read_bytes(), b"")
        self.assertTrue(self.arquivo.is_symlink())


if __name__ == "__main__":
    unittest.main()
