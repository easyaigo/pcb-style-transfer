import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import access_review as audit

FIXTURE = ROOT / "examples/field/access.json"


class AccessReview(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.bracket = self.data["obstacles"][1]

    def test_nominal_and_height(self):
        original = copy.deepcopy(self.data)
        r = audit.assess(self.data)
        self.assertEqual(self.data, original)
        self.assertEqual(r["decision"], "通过")
        self.assertFalse(r["bench_verified"])
        self.assertEqual(r["swept_mm"], [20, 6, 1, 36, 10, 4])
        self.assertTrue(r["checks"][1]["xy_overlap"])
        self.assertEqual(r["checks"][1]["gaps_mm"][2], 1)
        self.assertEqual(r["checks"][0]["gaps_mm"][1], 0.5)

    def test_motion_hits_only_between_endpoints(self):
        # The plug starts at x=20..24 and ends at 32..36. Bracket lies at 28..30.
        self.bracket["box"][2] = 3
        r = audit.assess(self.data)
        self.assertEqual(r["decision"], "回退")
        self.assertEqual(len(r["blocked"]), 1)
        self.assertIn("BRACKET", r["blocked"][0])

    def test_wrong_direction_and_another_missing_obstacle(self):
        self.data["actual_direction"] = "-x"
        self.data["obstacles"].pop()
        r = audit.assess(self.data)
        self.assertEqual(r["decision"], "回退")
        self.assertEqual(r["swept_mm"][0], 8)
        self.assertTrue(r["blocked"] and r["missing"])

    def test_every_axis_and_sign(self):
        for sign in ("+", "-"):
            for i, axis in enumerate("xyz"):
                direction = sign + axis
                with self.subTest(direction=direction):
                    r = audit.assess(dict(self.data, required_direction=direction,
                                          actual_direction=direction))
                    want = self.data["moving"].copy()
                    want[i + (3 if sign == "+" else 0)] += 12 if sign == "+" else -12
                    self.assertEqual(r["swept_mm"], want)

    def test_vertical_battery_removal(self):
        self.bracket["box"] = [21, 7, 5, 23, 9, 7]
        r = audit.assess(dict(self.data, actual_direction="+z", required_direction="+z"))
        self.assertEqual(r["decision"], "回退")
        self.assertIn("BRACKET", r["blocked"][0])

    def test_contact_even_at_zero_allowance(self):
        self.data["clearance"] = 0
        self.bracket["box"][2] = 4
        r = audit.assess(self.data)
        self.assertEqual(r["decision"], "回退")
        self.assertIn("擦边", r["blocked"][0])

    def test_decimal_boundary(self):
        self.data["clearance"] = 0.1
        self.bracket["box"][2] = 4.1
        self.assertEqual(audit.assess(self.data)["decision"], "通过")
        self.bracket["box"][2] = 4.099
        self.assertEqual(audit.assess(self.data)["decision"], "回退")

    def test_no_height_is_not_a_3d_intersection(self):
        self.bracket["box"][2] = None
        r = audit.assess(self.data)
        self.assertTrue(r["checks"][1]["xy_overlap"])
        self.assertEqual(r["decision"], "待查")
        self.assertFalse(r["blocked"])
        self.assertIsNone(r["checks"][1]["gaps_mm"][2])

    def test_no_inventory_substitutions(self):
        self.bracket["id"] = "SPARE"
        r = audit.assess(self.data)
        self.assertEqual(r["decision"], "待查")
        self.assertEqual(len(r["missing"]), 2)
        self.bracket["id"] = "C1"
        self.assertEqual(audit.assess(self.data)["decision"], "待查")

    def test_empty_area_requires_explicit_confirmation(self):
        data = dict(self.data, obstacles=[], expected=[])
        for flag in (None, False, 1, "true"):
            self.assertEqual(audit.assess(dict(data, empty_confirmed=flag))["decision"], "待查")
        self.assertEqual(audit.assess(dict(data, empty_confirmed=True))["decision"], "通过")
        self.assertEqual(audit.assess(dict(self.data, empty_confirmed=True))["decision"], "待查")
        data.pop("expected")
        self.assertEqual(audit.assess(dict(data, empty_confirmed=True))["decision"], "待查")

    def test_malformed_or_absent_inputs(self):
        for key in self.data:
            d = dict(self.data)
            d.pop(key)
            self.assertEqual(audit.assess(d)["decision"], "待查", key)
        for key, value in (("travel", True), ("travel", 0), ("unit", "mil"),
                           ("actual_direction", "x"), ("clearance", float("nan")),
                           ("clearance", -0.1), ("clearance", "0.2"), ("part", " P1"),
                           ("obstacles", [None]), ("expected", [{}]), ("travel", float("inf")),
                           ("moving", [0, 0, 0, 2, 0, 3]), ("moving", [0, 0, 0, 1, True, 1])):
            self.assertEqual(audit.assess(dict(self.data, **{key: value}))["decision"], "待查", key)

    def test_cli_codes_and_json(self):
        for f, status in ((FIXTURE, 0), (FIXTURE.parent, 2)):
            p = subprocess.run([sys.executable, "-B", audit.__file__, str(f), "--json"],
                               text=True, capture_output=True, timeout=10)
            self.assertEqual(p.returncode, status)
            self.assertFalse(json.loads(p.stdout)["bench_verified"])
        self.bracket["box"][2] = 3
        with patch.object(audit, "read_json", return_value=self.data), \
                patch.object(sys, "argv", ["access_review.py", str(FIXTURE), "--json"]), \
                patch.object(sys, "stdout", new_callable=io.StringIO) as stream:
            self.assertEqual(audit.main(), 1)
            self.assertEqual(json.loads(stream.getvalue())["decision"], "回退")

    def test_direction_independent_of_units(self):
        result = audit.assess(dict(self.data,unit="mil",actual_direction="-y"))
        self.assertEqual(result["decision"],"回退")
        self.assertTrue(result["missing"])

    def test_start_conflict_without_motion(self):
        self.bracket["box"] = [21,7,2,23,9,3]
        for field in ["travel", "actual_direction"]:
            r = audit.assess(dict(self.data, **{field:None}))
            self.assertEqual(r["decision"],"回退")
            self.assertIsNone(r["swept_mm"])
            self.assertTrue(r["missing"])
