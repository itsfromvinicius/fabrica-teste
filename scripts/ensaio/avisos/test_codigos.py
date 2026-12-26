import importlib
import pkgutil
import unittest

from scripts.ensaio import avisos


class Codigos(unittest.TestCase):
    def test_cada_aviso_tem_um_codigo_so_dele(self):
        nomes = [um.name for um in pkgutil.iter_modules(avisos.__path__) if not um.name.startswith("test_")]
        codigos = [importlib.import_module(f"scripts.ensaio.avisos.{nome}").CODIGO for nome in nomes]
        self.assertEqual(sorted(codigos), sorted(set(codigos)))


if __name__ == "__main__":
    unittest.main()
