import unittest
from pathlib import Path


class GuardaDosTitulos(unittest.TestCase):
    def test_todo_teste_de_titulo_cobre_texto_sem_titulo(self):
        for arquivo in Path(__file__).parent.glob("test_titulo_*.py"):
            texto = arquivo.read_text(encoding="utf-8")
            aviso = f"{arquivo.name}: falta test_texto_sem_titulo, que confirma None para texto sem #"
            self.assertIn("def test_texto_sem_titulo(", texto, aviso)
