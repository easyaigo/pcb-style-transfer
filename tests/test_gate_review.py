import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import gate_review as gate


class GateReview(unittest.TestCase):
    def setUp(self):
        self.g = json.loads(gate.DATA.read_text(encoding="utf-8"))["gate"]

    def test_missing_budget_does_not_promote(self):
        for budget in ({}, dict(vias=2, spread=.2), dict(vias=2, detour=1.2)):
            r = gate.assess(self.g, **budget)
            self.assertEqual(r["decision"], "待查")
            self.assertFalse(r["bench_verified"])

    def test_inclusive_limits_and_measured_legs(self):
        r = gate.assess(self.g, vias=2, detour=1.17835, spread=.17275)
        self.assertEqual(r["decision"], "分叉候选")
        self.assertEqual(r["first"][1]["totals_mm"], [16.03822, 13.41382])
        self.assertEqual(r["fork"][1]["totals_mm"], [12.81766, 12.99041])
        self.assertEqual(r["max_spread_mm"], [2.74482, .17275])
        self.assertEqual((r["via_delta"], r["ntdc_delta_mm"]), (2, 1.17835))
        self.assertFalse(r["bench_verified"])

    def test_budget_fallback_requires_first_to_fit(self):
        for vias, detour in [(1, 1.2), (2, 1.17834)]:
            result = gate.assess(self.g, vias=vias, detour=detour, spread=3)
            self.assertEqual(result["decision"], "保留首绘")
            result = gate.assess(self.g, vias=vias, detour=detour, spread=.2)
            self.assertEqual(result["decision"], "待查")
        r = gate.assess(self.g, vias=2, detour=1.2, spread=.17)
        self.assertEqual(r["decision"], "待查")

    def test_ties_and_longer_branches(self):
        self.g["fork_legs_mm"] = self.g["first_legs_mm"]
        r = gate.assess(self.g, vias=2, detour=1.2, spread=3)
        self.assertEqual(r["decision"], "保留首绘")
        self.g["fork_legs_mm"] = [[[12, 4], [12, 4]]] * 6
        r = gate.assess(self.g, vias=2, detour=1.2, spread=.2)
        self.assertEqual(r["decision"], "待查")
        self.assertIn("2B", r["longer_branches"])

    def test_invalid_evidence_and_budget(self):
        for kw in [dict(vias=True), dict(vias=1.2), dict(detour=-1), dict(spread=float("nan"))]:
            with self.assertRaises(ValueError):
                gate.assess(self.g, **kw)
        self.g["fork_legs_mm"][1] = [[1e308, 1e308], [1e308, 1e308]]
        with self.assertRaises(ValueError):
            gate.assess(self.g)
        self.g["fork_legs_mm"].pop()
        with self.assertRaises(ValueError):
            gate.assess(self.g)

    def test_cli_json_and_invalid_limit(self):
        cmd = [sys.executable, "-B", str(ROOT / "scripts/gate_review.py"), "--json",
               "--data", str(gate.DATA), "--vias", "2", "--detour", "1.2"]
        output = subprocess.check_output(cmd + ["--spread", ".2"], timeout=10)
        self.assertEqual(json.loads(output)["decision"], "分叉候选")
        invalid = subprocess.run(cmd + ["--spread", "inf"], capture_output=True, timeout=10)
        self.assertEqual(invalid.returncode, 2)
        self.assertEqual(invalid.stdout, b"")
