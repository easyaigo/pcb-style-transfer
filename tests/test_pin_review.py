import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from pin_review import Board, pin_cards, signal_review


def part(no, x, net='local', mpn='cap', sku='C0'):
    return dict(AddIntoBom=True, ManufacturerId=mpn, SupplierId=sku,
                pins=[dict(PadNumber=no, X=x, Y=0, Layer=1, Net=net)])


class PinTests(unittest.TestCase):
    def setUp(self):
        self.parts = {'U99': part(106, 0, 'local', 'STM32F407ZGT6TR', 'C1340481'),
                      'C101': part(2, 100)}
        self.data = dict(layout=self.parts, copper_layers=[1, 2], vias=[],
                         lines=[['local', 1, 0, 0, 100, 0, 5]])

    def test_resolve_without_saved_names(self):
        card, = pin_cards(Board(self.data))
        self.assertEqual(card['pins'], ['U99.106', 'C101.2'])
        self.assertEqual(card['measurements'][0]['path_mm'], 2.54)

    def test_wrong_package(self):
        self.parts['U99']['SupplierId'] = 'other'
        self.assertFalse(pin_cards(Board(self.data)))
        self.assertEqual(signal_review(Board(self.data))['measured'], 1)

    def test_ambiguous_and_multi_drop(self):
        self.parts['C2'] = part(1, 200)
        self.assertFalse(pin_cards(Board(self.data)))
        self.parts['C2']['pins'] *= 2
        self.assertFalse(signal_review(Board(self.data))['pairs'])
        self.assertFalse(pin_cards(Board(self.data)))

    def test_missing_evidence(self):
        self.data['lines'] = []
        review = signal_review(Board(self.data))
        self.assertEqual(review['measured'], 0)
        self.assertIsNone(review['pairs'][0]['path_mm'])
        self.assertFalse(review['extra_length_examples'])

    def test_interface_requires_matched_pair(self):
        self.parts['J1'] = part(2, 1, 'IO')
        esd = self.parts['U2'] = part(1, 2, 'IO', 'USBLC6-2SC6', 'C7519')
        esd['pins'] += part(6, 30, 'other')['pins']
        self.assertEqual(len(pin_cards(Board(self.data))), 1)
        esd['pins'][1]['Net'] = 'IO'
        self.assertEqual(len(pin_cards(Board(self.data))), 2)
