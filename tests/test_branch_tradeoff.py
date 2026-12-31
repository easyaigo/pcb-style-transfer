import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from branch_tradeoff import detect
from engineering_cases import validate


def fixture():
    def row(alias, length):
        def get(n):
            return dict(path_mm=n, vias=0, direct_mm=1, ends_mil=[0, 0])
        return dict(src=alias, dst='N1.9', samples={'p': get(5), 'q': get(length)})
    return dict(schema=1, versions=[dict(id=k, label=k, source='模拟') for k in 'pq'],
                bench_verified=False, cases=[dict(id='divider', topic='测试', refs=['N1', 'P1', 'P2'],
                tradeoff='两臂', risk='变化', verify='测量', pairs=[row('P1.1', 4), row('P2.2', 7)])])


class Tradeoffs(unittest.TestCase):
    def test_shared_destination(self):
        r = detect(validate(fixture()))
        change, = r['changes']
        self.assertEqual(change['pin'], 'N1.9')
        self.assertEqual(change['shorter']['delta_mm'], -1)
        self.assertEqual(change['longer']['delta_mm'], 2)

    def test_component_match_is_not_enough(self):
        data = fixture()
        data['cases'][0]['pairs'][1]['dst'] = 'N1.8'
        self.assertFalse(detect(validate(data))['changes'])

    def test_missing_not_a_winner(self):
        data = fixture()
        data['cases'][0]['pairs'][0]['samples']['q'].update(
            path_mm=None, vias=None, ends_mil=[None, None], reason='未量到')
        r = detect(validate(data))
        self.assertEqual(r['unresolved'], 1)
        self.assertFalse(r['changes'])

    def test_small_change(self):
        data = fixture()
        data['cases'][0]['pairs'][0]['samples']['q'].update(path_mm=4.98, ends_mil=[1, 1])
        self.assertTrue(detect(validate(data))['changes'][0]['below_correction'])
