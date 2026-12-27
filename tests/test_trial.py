import json
import sys
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import trial


class Compare(unittest.TestCase):
    def setUp(self):
        self.board = trial.read(ROOT / 'examples' / '01_choice.json')
        self.style = trial.read(trial.DEFAULT)

    def test_same_board(self):
        baseline = trial.run(self.board, self.style, False)
        styled = trial.run(self.board, self.style)
        self.assertEqual(baseline['selected'], 'A')
        self.assertEqual(styled['selected'], 'B')
        self.assertEqual([r['style']['hits'] for r in styled['candidates']], [3, 6])

    def test_roles_survive_renumbering(self):
        self.board['roles']['crystal'] = 'XT243'
        self.board['roles']['osc_in'] = 'REMOTE_CLK'
        for c in self.board['candidates']:
            c['xy_mm']['XT243'] = c['xy_mm'].pop('Y9')
            c['paths']['REMOTE_CLK'] = c['paths'].pop('CLK_IN')
        result = trial.run(self.board, self.style)
        self.assertEqual(result['selected'], 'B')
        self.assertEqual(result['candidates'][1]['style']['placement']['anchor'], 'XT243')

    def test_profile_configuration(self):
        self.style['placement']['max_center_distance_mm'] = 2.2
        self.assertEqual(trial.run(self.board, self.style)['candidates'][1]['style']['hits'], 5)

    def test_out_of_scope(self):
        self.board['scope'] = '两层板'
        self.assertEqual(trial.run(self.board, self.style)['decision'], '待查')

    def test_reject(self):
        c = trial.read(ROOT / 'examples' / '02_reject.json')
        for enabled in [True, False]:
            row = trial.run(c, self.style, enabled)['candidates'][0]
            self.assertEqual(row['decision'], '回退')
            self.assertEqual(row['blocked'], ['J5 移位', '飞线增加', '独立铜区混网'])

    def test_safeguards(self):
        b = self.board['candidates'].pop()
        self.board['candidates'] = [b]
        for field, value in [('return_intact', False), ('copper', ['L2:GND']),
                             ('reopen', {'drc': 1}), ('reopen', {'pin_nets_unchanged': False}),
                             ('reopen', {'ratlines': 2}), ('reopen', {'erc': 1})]:
            with self.subTest(field=field, value=value):
                self.board['candidates'] = [{**b, field: value}]
                self.assertEqual(trial.run(self.board, self.style)['decision'], '回退')

    def test_no_silent_pass(self):
        b = self.board['candidates'].pop()
        for field in ('return_intact', 'copper', 'reopen', 'paths', 'length_mm',
                      'ratlines', 'domains_separate', 'xy_mm'):
            with self.subTest(field=field):
                self.board['candidates'] = [{k: v for k, v in b.items() if k != field}]
                self.assertEqual(trial.run(self.board, self.style)['decision'], '待查')
        b['reopen']['drc'] = False
        self.board['candidates'] = [b]
        self.assertEqual(trial.run(self.board, self.style)['decision'], '待查')

    def test_all_protected_pours_removed(self):
        b = self.board['candidates'][1]
        self.board['candidates'] = [b]
        b['copper'] = []
        self.assertEqual(trial.run(self.board, self.style)['decision'], '回退')
        del b['copper']
        self.assertEqual(trial.run(self.board, self.style)['decision'], '待查')

    def test_unknown_roles(self):
        self.board['roles']['crystal'] = 'C81'
        self.assertEqual(trial.run(self.board, self.style)['decision'], '待查')

    def test_missing_drc_cli(self):
        out = subprocess.check_output([sys.executable, str(ROOT / 'scripts/trial.py'),
                                       str(ROOT / 'examples/03_review.json'), '--json'])
        record = json.loads(out)
        self.assertIsNone(record['selected'])
        self.assertEqual(record['decision'], '待查')
        self.assertEqual(record['candidates'][0]['missing'], ['重开复核/drc'])


if __name__ == '__main__':
    unittest.main()
