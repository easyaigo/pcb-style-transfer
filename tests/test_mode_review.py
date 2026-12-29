from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from mode_review import assess, read_json


class TestModes(unittest.TestCase):
    def setUp(self):
        self.board = read_json(ROOT/'examples/field/modes.json')
        self.actual = self.board['observed']

    def fixed(self):
        self.actual['LOW']['R3.1'] = 'rail:IO_LOW'

    def test_only_high_would_miss_failure(self):
        report = assess(self.board)
        self.assertEqual(report['decision'],'回退')
        self.assertIn('LOW R3.1',report['blocked'][0])
        self.assertEqual(len(report['blocked']),1)
        self.fixed()
        report = assess(self.board)
        self.assertEqual(report['decision'],'通过')
        self.assertEqual(len(report['checked']),8)
        self.assertFalse(report['bench_verified'])

    def test_missing_mode(self):
        del self.actual['LOW']
        self.assertEqual(assess(self.board)['decision'],'待查')

    def test_nc_is_explicit(self):
        self.fixed()
        for invalid in (False, '', 'net:', None, 0, 'GND'):
            self.actual['HIGH']['J2.2'] = invalid
            self.assertEqual(assess(self.board)['decision'],'待查')
        self.actual['HIGH']['J2.2'] = 'net:NC'
        self.assertEqual(assess(self.board)['decision'],'回退')

    def test_different_evidence_types(self):
        self.actual['LOW']['R3.1'] = 'net:IO_LOW'
        self.assertEqual(assess(self.board)['decision'],'待查')

    def test_missing_and_blocked(self):
        del self.actual['HIGH']['J2.1']
        r = assess(self.board)
        self.assertEqual(r['decision'],'回退')
        self.assertTrue(r['missing'])

    def test_not_in_independent_list(self):
        self.fixed()
        self.board['pins'].pop()
        self.assertEqual(assess(self.board)['decision'],'待查')

    def test_cannot_drop_same_pin_on_both_sides(self):
        self.fixed()
        for key in ('expected','observed'):
            del self.board[key]['HIGH']['J2.2']
        self.assertEqual(assess(self.board)['decision'],'待查')

    def test_unexpected_modes(self):
        self.fixed()
        self.actual['startup'] = {}
        self.assertEqual(assess(self.board)['decision'],'待查')

    def test_no_empty_victories(self):
        for bad in ({}, [], None, dict(pins=[], expected={}, observed={}),
                    dict(self.board, pins=['J2.2','J2.2'], observed={})):
            self.assertEqual(assess(bad)['decision'],'待查')

    def test_missing_same_mode_on_both_sides(self):
        for key in ('expected','observed'):
            del self.board[key]['LOW']
        self.assertEqual(assess(self.board)['decision'],'待查')

    def test_cross_mode_physical_contradictions(self):
        self.fixed()
        for pin, change in [('J2.2','net:3V3'),('J2.3','net:1V8'),('R3.1','net:IO_LOW')]:
            original = self.actual['LOW'][pin]
            for key in ('expected','observed'):
                self.board[key]['LOW'][pin] = change
            self.assertEqual(assess(self.board)['decision'],'待查')
            for key in ('expected','observed'):
                self.board[key]['LOW'][pin] = original

    def test_mode_inventory_required(self):
        self.fixed()
        for value in (None,[],['HIGH','HIGH'],[{}],['HIGH']):
            self.assertEqual(assess(dict(self.board, required_modes=value))['decision'],'待查')
