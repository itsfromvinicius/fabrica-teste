import unittest

from texto import iniciais


class Iniciais(unittest.TestCase):
    def test_duas_palavras(self):
        self.assertEqual(iniciais("ana maria"), "AM")
