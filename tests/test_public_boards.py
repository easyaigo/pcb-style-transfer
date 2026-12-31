import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from public_boards import records, lookup, source, verify, extract, load


class PublicReviewTest(unittest.TestCase):
    def test_all_have_provenance_and_use(self):
        db = records()
        seen = set()
        for item in db['cases']:
            self.assertTrue(item['evidence'].startswith('https://github.com/'))
            for k in ('fact', 'action', 'limit', 'license', 'account', 'kind'):
                self.assertTrue(item[k])
            seen.update(item['files'])
        self.assertEqual(seen, set(db['boards']))
        self.assertEqual(len({b['sha256'] for b in db['boards'].values()}), len(seen))
        for b in db['boards'].values():
            self.assertRegex(b['sha256'], '^[a-f0-9]{64}$')
            self.assertIn(b['commit'], source(b))
            self.assertIn('raw.githubusercontent.com/', source(b, True))

    def test_two_independent_projects(self):
        obs = {k: v['observed'] for k, v in records()['boards'].items()}
        self.assertEqual(obs['fc-a']['cc'], [])
        for name, refs in [('fc-b', ['R6', 'R5']), ('perdican', ['R2', 'R1'])]:
            conn, = obs[name]['cc']
            self.assertEqual(conn['status'], 'two_branches')
            self.assertEqual([conn[k]['resistors'][0]['ref'] for k in ('cc1', 'cc2')], refs)
        self.assertEqual(obs['tw19after']['cc'][0]['status'], 'incomplete')

    def test_repeated_tabs_masks_and_unknowns(self):
        db = records()
        obs = {k: v['observed'] for k, v in db['boards'].items()}
        self.assertEqual(lookup(db, '手焊')[0]['files'], ['tw19before', 'tw19after'])
        pads = obs['usb1']['parts']['P1']['pads']
        self.assertEqual(sum(p[0] == 'S1' for p in pads), 4)
        for side in ['F.Mask', 'B.Mask']:
            self.assertEqual(obs['reflow1']['counts']['mask_graphics'][side] -
                             obs['reflow0']['counts']['mask_graphics'][side], 2)
        self.assertTrue(all(r['path_mm'] is None for r in obs['rgbw']['pairs']))
        self.assertEqual(len(obs['probelab']['pairs']), 12)

    def test_offline_fails_closed(self):
        with TemporaryDirectory() as name:
            folder = Path(name)
            p = folder/'demo.kicad_pcb'
            raw = b'(kicad_pcb (version 20240108))'
            p.write_bytes(raw)
            row = dict(bytes=len(raw), sha256=sha256(raw).hexdigest(), spec={}, observed=extract(load(p), {}))
            verify(folder, 'demo', row)
            with self.assertRaises(ValueError):
                verify(folder, 'demo', dict(row, observed={}))
            p.write_bytes(raw.replace(b'8', b'9'))
            with self.assertRaises(ValueError):
                verify(folder, 'demo', row)
            with self.assertRaises(ValueError):
                verify(folder, '../demo', row)
