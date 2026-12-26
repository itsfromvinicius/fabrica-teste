import importlib
import pkgutil
import unittest

from scripts.ensaio import recados


class Codigos(unittest.TestCase):
    def test_cada_recado_tem_um_codigo_so_dele(self):
        nomes = [um.name for um in pkgutil.iter_modules(recados.__path__) if not um.name.startswith("test_")]
        modulos = [importlib.import_module(f"{recados.__name__}.{nome}") for nome in nomes]
        codigos = [modulo.CODIGO for modulo in modulos if hasattr(modulo, "CODIGO")]
        self.assertEqual(sorted(codigos), sorted(set(codigos)))


if __name__ == "__main__":
    unittest.main()
