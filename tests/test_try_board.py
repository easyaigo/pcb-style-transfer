import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import try_board as demo


class TryBoard(unittest.TestCase):
    def test_input(self):
        for text in ('NaN', '-1', '', '2.99', '6.01', '4e0', '4.499'):
            with self.assertRaises(argparse.ArgumentTypeError):
                demo.parse_height(text)

    def test_threshold(self):
        case = ROOT/'examples/05_assembly.json'
        before = case.read_bytes()
        for hundredths in range(300, 601):
            h = demo.parse_height(f'{hundredths/100:.2f}')
            result = demo.experiment(h)
            self.assertEqual(result['selected'], 'B' if hundredths >= 450 else 'A')
            self.assertEqual(result['raise_by_mm'], max(0,450-hundredths)/100)
            self.assertEqual(result['contact_mm'], [4,10] if hundredths <= 400 else None)
            self.assertFalse(result['evidence']['bench_verified'])
        self.assertEqual(before, case.read_bytes())

    def test_disable_style(self):
        item = demo.experiment(demo.parse_height('4.50'), style=False)
        self.assertEqual((item['b_status'], item['selected']), ('可选', 'A'))

    def test_cli_unknown(self):
        out = io.StringIO()
        with patch.object(sys, 'argv', ['try_board.py','--height','unknown','--json']), redirect_stdout(out):
            demo.main()
        rows = json.loads(out.getvalue())['trials']
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]['b_status'], rows[0]['selected']), ('待查', 'A'))
        self.assertIsNone(rows[0]['raise_by_mm'])
        self.assertIsNone(rows[0]['gap_mm'])

    def test_no_side_view(self):
        out = io.StringIO()
        with patch.object(sys, 'argv', ['try_board.py','--both-unknown','--json']), redirect_stdout(out):
            demo.main()
        row, = json.loads(out.getvalue())['trials']
        self.assertEqual((row['a_status'],row['b_status']), ('待查','待查'))
        self.assertIsNone(row['selected'])
        for part in row['evidence']['candidates']:
            self.assertTrue(part['missing'])
            self.assertFalse(part['blocked'])
