import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from collect_experience import compile_data, evidence
from run import save


def fake(x):
    def part(u):
        return {'pins': [dict(X=u, Y=0, PadNumber='1', Net='TEST', Layer=1)]}
    return dict(schema=1, unit='mil', copper_layers=[1, 2], layout={'J3': part(0), 'J5': part(x)},
                lines=[['TEST', 1, 0, 0, x, 0, 6]], vias=[], pours=[], issues=[], passed=True,
                ratlines=0, erc=[dict(ok=False, issues=[{}])])


class CollectTest(unittest.TestCase):
    def test_direct_from_two_rechecks(self):
        a, b = fake(120), fake(80)
        d = compile_data([(a, False, 'a'), (b, False, 'b')])
        self.assertIn('ERC 有提示', d['versions'][0]['source'])
        pair = d['cases'][0]['pairs'][0]
        self.assertEqual(pair['samples']['v2']['path_mm'], 2.032)

    def test_missing_not_zero(self):
        a, b = fake(100), fake(60)
        b['lines'] = []
        d = compile_data([(a, False, 'a'), (b, False, 'b')])
        self.assertIsNone(d['cases'][0]['pairs'][0]['samples']['v2']['path_mm'])

    def test_mixed_and_repeated_sources(self):
        a = fake(40)
        b = deepcopy(a)
        b['layout']['J3']['pins'][0]['Net'] = 'other'
        for v in [[], [(a, False, 'a')], [(a, False, 'a'), (b, False, 'b')],
                  [(a, False, 'a'), (a, False, 'a')]]:
            with self.assertRaises(ValueError):
                compile_data(v)

    def test_receipt_required(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            sig = dict(sha256='test')
            save(root/'integrity.json', dict(complete=False, unchanged=True, before=sig, after=sig))
            with self.assertRaisesRegex(ValueError, '原件检查'):
                evidence(root)
            save(root/'integrity.json', dict(complete=True, unchanged=True, before=sig, after=sig))
            save(root/'board.json', dict(fake(80), ratlines=2))
            with self.assertRaisesRegex(ValueError, '原生检查'):
                evidence(root)

    def test_snapshot_bound_to_receipt(self):
        from hashlib import sha256
        with TemporaryDirectory() as folder:
            root = Path(folder)
            sig = dict(sha256='test')
            save(root/'board.json', fake(80))
            save(root/'review.json', dict(grid_4mil=False))
            hashes = {f.name: sha256(f.read_bytes()).hexdigest() for f in root.glob('*.json')}
            save(root/'integrity.json', dict(complete=True, unchanged=True, before=sig,
                                             after=sig, evidence=hashes))
            self.assertEqual(evidence(root)[2], hashes['board.json'])
            save(root/'review.json', dict(grid_4mil=True))
            with self.assertRaisesRegex(ValueError, '快照'):
                evidence(root)
