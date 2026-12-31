from pathlib import Path
from tempfile import TemporaryDirectory
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from decision_notes import ROOT, active, apply, confirm, propose, save
from oscillator_review import cards
from public_boards import records


def memo():
    return confirm(propose('crystal', '一个分支更长'), '同网单负载', '先查回流与过孔', '串阻隔开时分开量',
                   return_first=True)


class DecisionTest(unittest.TestCase):
    def test_measurement_remains_a_question(self):
        history = ROOT/'examples/engineering/measurements.json'
        # The installed edition can contain user-owned data, use an in-memory demo instead.
        with patch('decision_notes.load', return_value=dict(versions=[dict(id='a'),dict(id='b')],
                  cases=[dict(id='d', pairs=[dict(src='A',dst='B',samples=dict(
                      a=dict(path_mm=5), b=dict(path_mm=6)))])])), patch('decision_notes.detect',
                  return_value=dict(changes=[dict(pin='C', case='d', shorter=dict(pair=['A','C']),
                                                 longer=dict(pair=['C','B']))])):
            row = propose('feedback','两路反向变化', history, 'a','b','C')
        self.assertEqual(row['evidence'][0]['other_arm']['after_mm'], 6)
        with TemporaryDirectory() as root:
            out = Path(root)/'draft.json'
            save(out, row)
            self.assertEqual(active(root), {})
            self.assertEqual(out.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                save(out, row)

    def test_different_board_changes_next_question(self):
        with TemporaryDirectory() as root:
            save(Path(root)/'note.json', memo())
            notes = active(root)
            self.assertNotIn('history', notes['crystal'])
            cases = records()['boards']
            for key, expect in [('hackro', True),('fc-b', False)]:
                row, = apply(cards(cases[key]['observed']['oscillator']), notes)
                self.assertEqual(any('有换层' in s for s in row['priority_checks']), expect)
                self.assertIn('暂不选版', row['action'])
                self.assertNotIn('一个分支更长', row['action'])
            wrong = dict(scope='feedback', action='old')
            self.assertEqual(apply([wrong], notes), [dict(scope='feedback', action='old')])

    def test_invalid_and_conflicts(self):
        with self.assertRaises(ValueError):
            confirm(propose('switch','负载'), 'x', 'x', 'y', return_first=True)
        with self.assertRaises(ValueError):
            confirm(memo(), 'x', 'x', 'x')
        with self.assertRaises(ValueError):
            save(ROOT/'test.json', memo())
        with TemporaryDirectory() as root:
            save(Path(root)/'a.json', memo())
            save(Path(root)/'b.json', memo())
            with self.assertRaises(ValueError):
                active(root)

    def test_notes_remain_text(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, PCB_DECISIONS=''):
            note = confirm(propose('feedback', '换分压网络'), '取样', '<b>plain</b>', '远端取样', '避开干扰')
            save(Path(folder)/'fb.json', note)
            result, = apply([dict(scope='feedback', action='原检查')], active(folder))
            self.assertIn('避开干扰', result['action'])
            self.assertTrue(result['action'].endswith('原检查'))
            self.assertNotIn('priority_checks', result)
