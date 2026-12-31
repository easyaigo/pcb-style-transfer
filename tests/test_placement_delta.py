import copy
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from placement_delta import compare


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.a = dict(layout={'A': dict(pins=[dict(PadNumber=1, Net='CLK', X=0, Y=0)]),
                              'B': dict(pins=[dict(PadNumber=2, Net='CLK', X=100, Y=0)])},
                      lines=[['CLK', 1, 0, 0, 300, 0, 6]], vias=[], unit='mil', copper_layers=[1, 2])
        self.b = copy.deepcopy(self.a)
        self.cards = [dict(measurements=[dict(src='A.1', dst='B.2')])]

    def test_distance_not_route(self):
        self.b['layout']['A']['pins'][0]['X'] = -100
        self.b['vias'] = [['CLK', 0, 0, 12, 24]]
        answer = compare(self.a, self.b, self.cards, 'other')
        self.assertEqual(answer['distances'][0]['other'], 5.08)
        self.assertEqual(answer['other'], dict(lines_mm=7.62, vias=1))

    def test_different_nets(self):
        self.b['layout']['A']['pins'][0]['Net'] = 'unknown'
        with self.assertRaises(ValueError):
            compare(self.a, self.b, self.cards, 'other')

    def test_side_or_population_change(self):
        self.b['layout']['A']['AddIntoBom'] = False
        with self.assertRaises(ValueError):
            compare(self.a, self.b, self.cards, 'other')

    def test_units(self):
        self.b['unit'] = 'mm'
        with self.assertRaises(ValueError):
            compare(self.a, self.b, self.cards, 'other')
