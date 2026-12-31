import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from oscillator_review import Board, analyze, cards, compare
from public_boards import records


def sample():
    def pin(no, net, x, y):
        return dict(PadNumber=no, Net=net, Layer=1, X=x, Y=y)
    def part(value, footprint, *pins):
        return dict(value=value, footprint=footprint, AddIntoBom=True, pins=list(pins))
    parts = dict(U42=part('RP2040','QFN-56', pin('20','CLK',0,0), pin('57','GND',0,30)),
                 Y7=part('12MHz','Crystal:Crystal_SMD', pin('3','CLK',100,0), pin('1','OUT',120,0)),
                 C35=part('10p','C_0402', pin('2','CLK',60,20), pin('1','GND',60,40)))
    return dict(layout=parts, unit='mil', copper_layers=[1,2], vias=[['GND',60,50,8,18]],
                lines=[['CLK',1,0,0,100,0,6], ['CLK',1,60,0,60,20,6], ['GND',1,60,40,60,50,8]])


class OscillatorTest(unittest.TestCase):
    def test_relabelled_branch(self):
        result = analyze(Board(sample()))
        row, = result['rows']
        self.assertEqual([r['path_mm'] for r in row['measurements']], [2.54, 2.032, 1.524])
        self.assertEqual(row['ground']['path_mm'], .254)
        self.assertFalse(row['ground']['plane_checked'])
        self.assertIsNone(result['winner'])
        self.assertIn('C35.1', cards(result)[0]['pins'])

    def test_stop_on_wrong_role_or_domain(self):
        for field, key, val in [('U42','value','unknown'),('C35','AddIntoBom',False),
                                ('Y7','footprint','Connector')]:
            d = sample()
            d['layout'][field][key] = val
            self.assertFalse(analyze(Board(d))['rows'])
        d = sample()
        d['layout']['C35']['pins'][1]['Net'] = 'GND2'
        self.assertFalse(analyze(Board(d))['rows'])
        d = sample()
        d['uncertain_nets'] = ['CLK']
        self.assertFalse(analyze(Board(d))['rows'])

    def test_unresolved_without_copper(self):
        d = sample()
        d['lines'] = []
        row, = analyze(Board(d))['rows']
        self.assertFalse(row['complete'])
        self.assertIsNone(row['ground']['path_mm'])
        self.assertEqual(row['ground']['direct_mm'], .254)
        self.assertIsNone(row['measurements'][0]['vias'])
        d['vias'].append(['GND',70,40,8,18])
        self.assertIsNone(analyze(Board(d))['rows'][0]['ground']['direct_mm'])

    def test_compare_rejects_replacement(self):
        d = sample()
        d['layout']['C35']['value'] = '33p'
        with self.assertRaises(ValueError):
            compare(Board(sample()), Board(d))
        d = sample()
        d['lines'] = []
        report = compare(Board(sample()), Board(d))
        self.assertTrue(all(r['delta_mm'] is None for r in report['changes'][0]['pairs']))
        self.assertIsNone(report['winner'])

    def test_another_authors_board(self):
        b = records()['boards']
        example = b['hackro']['observed']['oscillator']
        row, = example['rows']
        self.assertEqual((row['mcu'], row['capacitor'], row['crystal']), ('U1.20', 'C15.2', 'Y1.3'))
        self.assertEqual([p['vias'] for p in row['measurements']], [2,0,2])
        self.assertEqual(example['skipped'][0]['pin'], 'U1.21')
        self.assertFalse(b['perdican']['observed']['oscillator']['rows'])
        self.assertIsNone(b['probelab']['observed']['oscillator']['rows'][0]['ground']['path_mm'])
