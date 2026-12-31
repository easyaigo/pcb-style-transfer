"""Exercise actual supplied motion and six equivalent coordinate systems."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import access_review as review


class Contact(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT/'examples/field/access.json').read_text())
        self.bracket = self.data['obstacles'][1]['box']
        self.bracket[2] = 3

    def check(self):
        return review.assess(self.data)['checks'][1]

    def test_fixture(self):
        self.assertEqual(self.check()['contact_mm'], [4, 10])
        self.assertIsNone(self.check()['shortfall_mm'])
        self.bracket[2] = 4
        self.assertEqual(self.check()['contact_mm'], [4, 10])

    def test_all_directions(self):
        for direction in review.DIRECTIONS:
            axis = 'xyz'.index(direction[1])
            low = 6 if direction[0] == '+' else -6
            obstacle = [0, 0, 0, 2, 2, 2]
            obstacle[axis], obstacle[axis+3] = low, low+2
            data = dict(self.data, moving=[0, 0, 0, 2, 2, 2], actual_direction=direction,
                        required_direction=direction, expected=['x'], obstacles=[dict(id='x', box=obstacle)])
            self.assertEqual(review.assess(data)['checks'][0]['contact_mm'], [4, 8], direction)

    def test_partial_and_single_point(self):
        self.data['travel'] = 4
        self.assertEqual(self.check()['contact_mm'], [4, 4])
        self.data['travel'] = 3
        self.assertIsNone(self.check()['contact_mm'])
        self.bracket[0] = 22
        self.assertEqual(self.check()['contact_mm'], [0, 3])

    def test_clearance_and_unknown(self):
        self.bracket[2] = 4.49
        self.assertEqual(self.check()['shortfall_mm'], 0.01)
        self.assertIsNone(self.check()['contact_mm'])
        self.bracket[2] = 4.5
        self.assertIsNone(self.check()['shortfall_mm'])
        self.assertEqual(review.assess(self.data)['decision'], '通过')
        self.bracket[2] = None
        self.assertIsNone(self.check()['contact_mm'])
        self.assertEqual(review.assess(self.data)['decision'], '待查')
        self.bracket[2] = 3
        self.data['travel'] = None
        self.assertIsNone(self.check()['contact_mm'])
        self.assertEqual(review.assess(self.data)['decision'], '待查')
