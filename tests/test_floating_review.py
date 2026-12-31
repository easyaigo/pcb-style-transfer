from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from floating_review import channel, floating_review, MODULE, DRIVER, SWITCH
from pin_review import Board


def component(role, nets, x):
    return dict(ManufacturerId=role[0], SupplierId=role[1], AddIntoBom=True, pins=[
        dict(PadNumber=str(n), Net=net, Layer=1, X=x, Y=n*100) for n, net in nets.items()])


class Gates(unittest.TestCase):
    def setUp(self):
        r = ('resistor', 'C10')
        self.parts = dict(U27=component(DRIVER, {3: 'GND', 4: 'BGND_1', 5: 'GDRV_1', 6: 'B12_1'}, 0),
                          PS11=component(MODULE, {1: 'GND', 2: 'V', 3: 'BGND_1', 4: 'B12_1'}, -100),
                          R1=component(r, {1: 'GA_1', 2: 'GDRV_1'}, 100),
                          R2=component(r, {1: 'GB_1', 2: 'GDRV_1'}, 300),
                          R3=component(r, {1: 'GDRV_1', 2: 'BGND_1'}, 250),
                          Q9=component(SWITCH, {1: 'GA_1', 2: 'BGND_1'}, 200),
                          Q8=component(SWITCH, {1: 'GB_1', 2: 'BGND_1'}, 500),
                          C1=component(('cap', 'C20'), {1: 'BGND_1', 2: 'B12_1'}, -200))
        self.d = dict(layout=self.parts, lines=[['GDRV_1', 1, 0, 500, 100, 200, 6],
                                               ['GA_1', 1, 100, 100, 200, 100, 6]],
                      vias=[], copper_layers=[1, 2], pours=[dict(Net='BGND_1', Layer=2)])

    def test_reversed_resistor_and_pulldown(self):
        row = channel(Board(self.d), 1)
        self.assertFalse(row['problems'])
        a, b = row['branches']
        self.assertEqual(a['segments'][0]['dst'], 'R1.2')
        self.assertAlmostEqual(a['total_mm'], (10**.5 + 1)*2.54, places=4)
        self.assertIsNone(b['total_mm'])
        self.assertEqual(len(row['bypass']), 1)

    def test_wrong_source_even_with_correct_pour(self):
        self.parts['Q8']['pins'][1]['Net'] = 'BGND_4'
        self.assertIn('Q8.2', channel(Board(self.d), 1)['problems'][0])

    def test_missing_pour_and_secondary(self):
        self.d['pours'].clear()
        self.parts['PS11']['pins'][2]['Net'] = 'GND'
        self.assertEqual(len(channel(Board(self.d), 1)['problems']), 2)

    def test_guard_unrelated_board(self):
        self.assertEqual(floating_review(Board(self.d)), ([], []))

    def test_partial_six_domain_board(self):
        for i in (2, 3, 4):
            self.parts['U' + str(i)] = component(DRIVER, {5: 'GDRV_' + str(i)}, 20*i)
        channels, cards = floating_review(Board(self.d))
        self.assertEqual(len(channels), 6)
        self.assertEqual(len(cards), 5)
        self.assertIn('第 6 路', cards[-1]['title'])
