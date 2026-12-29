import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import review_cases as review


class ReviewCases(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(review.DATA.read_text(encoding="utf-8"))
        self.stats = [x["metrics"] for x in review.review(self.data)]

    def test_gate_uses_both_segments(self):
        m = self.stats[0]
        a, b = (version[1] for version in m["channels"])
        self.assertEqual(a["totals_mm"], [16.03822, 13.41382])
        self.assertEqual(b["totals_mm"], [12.81766, 12.99041])
        self.assertEqual(m["max_spread_mm"], [2.74482, 0.17275])
        self.assertGreater(m["ch2_net_delta_mm"], 0)
        self.assertEqual(m["via_delta"], 2)
        self.data["gate"]["first_legs_mm"][1][0][1] = None
        with self.assertRaises(ValueError):
            review.review(self.data)

    def test_nearest_pad_can_change(self):
        m = self.stats[1]
        self.assertEqual([s["pads"] for s in m["nearest"]], [["U9.3"], ["U9.4"]])
        self.assertEqual(m["fixed_pin_delta_mm"], 1.2238)
        self.assertEqual(m["nearest_delta_mm"], -2.77168)
        self.data["debug"]["U9.4"][1] = None
        with self.assertRaises(ValueError):
            review.review(self.data)

    def test_nominal_is_not_effective(self):
        self.assertEqual(self.stats[2]["nominal_uF"], [0.3, 14.4])
        self.assertIsNone(self.stats[2]["effective_uF"])

    def test_feedback_paths_move_opposite_ways(self):
        self.assertLess(self.stats[3]["net_delta_mm"], 0)
        self.assertEqual(self.stats[3]["branch_delta_mm"], [0.58571, -6.26735])

    def test_oscillator_includes_load(self):
        self.assertEqual(self.stats[4]["via_delta"], -2)
        self.assertEqual(self.stats[4]["path_delta_mm"]["xtal_load_mm"], 1.57672)

    def test_capacitor_paths(self):
        self.assertEqual(self.stats[5]["path_delta_mm"], [-4.97994, -11.58346])

    def test_separation_and_completeness(self):
        self.assertEqual(self.stats[6]["reference"], "两路摘要未见异常")
        self.assertEqual(self.stats[6]["injected"], "混网拦截")
        self.data["ground"]["injected"][0]["other_networks"] = None
        with self.assertRaises(ValueError):
            review.review(self.data)

    def test_signed_gap_and_cli(self):
        self.assertEqual(self.stats[7]["overlap"], [True, False])
        self.assertEqual(self.stats[7]["gap_mm"], [-1.6002, 2.8448])
        output = subprocess.check_output([sys.executable, "-B", str(ROOT/"scripts/review_cases.py"),
                                          "--json"], timeout=10)
        result = json.loads(output)
        self.assertFalse(result["bench_verified"])
        self.assertEqual(len(result["cases"]), 8)
