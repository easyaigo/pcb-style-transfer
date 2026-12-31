from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from inspect_board import counts, erc_findings
from board_review import build_review
from review_html import render


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.d = dict(layout={'J1': dict(pins=[dict(PadNumber=1, Net='A', X=0, Y=0, Layer=1)])},
                      unit='mil', copper_layers=[1, 2], vias=[], other_vias=[], pads=[],
                      lines=[], pours=[], pcb='<script>1</script>', warnings=[], ratlines=0,
                      issues=[], passed=True, erc=[])

    def html(self):
        d = self.d
        return render(d, build_review(d, erc_findings(d)), counts(d), 'Board')

    def test_private_no_external_content(self):
        html = self.html()
        self.assertNotIn('<script', html)
        self.assertIn('&lt;script&gt;', html)
        self.assertIn('未检查', html)
        self.assertNotIn('href="#domains"', html)
        self.assertNotIn('href="#compare"', html)

    def test_erc_and_drc_failures_visible(self):
        self.d.update(erc=[dict(ok=False, issues=[dict(rule='RULE', type='warn', primitives=[] )])],
                      issues=[dict(message='<img onerror=alert(1)>')], passed=False)
        html = self.html()
        self.assertIn('RULE', html)
        self.assertIn('先处理 PCB', html)
        self.assertNotIn('<img', html)

    def test_mount_diagram(self):
        self.d['layout']['J1']['bbox'] = dict(minX=-50, minY=-60, maxX=50, maxY=60)
        self.d['pads'] = [dict(X=10, Y=0, Hole=['ROUND', 100], Metallization=False)]
        self.assertIn('<svg', self.html())
