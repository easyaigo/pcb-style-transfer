import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from population import SAMPLE, assess


class Population(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(SAMPLE.read_text(encoding="utf-8"))

    def result(self, decision):
        before = copy.deepcopy(self.data)
        result = assess(self.data)
        self.assertEqual(self.data, before)
        self.assertEqual(result["decision"], decision, result)
        return result

    def test_native_full_and_fitted_coordinate_exports(self):
        self.assertEqual(self.result("通过")["expected_fitted"], ["C1", "C2", "R1"])
        self.data["cpl_scope"] = "fitted"
        self.assertIn("R2", str(self.result("回退")["blocked"]))
        self.data["cpl"].pop(1)
        self.result("通过")
        self.data["cpl_scope"] = "all"
        self.result("回退")

    def test_equal_counts_but_wrong_bom_population(self):
        self.data["bom"][1]["refs"] = "R2"
        reasons = " ".join(self.result("回退")["blocked"])
        for ref in ("R1", "R2"):
            self.assertIn(ref, reasons)

    def test_duplicate_refs_across_and_inside_groups(self):
        self.data["bom"][1]["refs"] = "C1"
        self.assertIn("重复", str(self.result("回退")["blocked"]))
        self.data["bom"] = [{"refs": "C1,C1,C2,R1", "qty": 4}]
        self.assertIn("重复", str(self.result("回退")["blocked"]))

    def test_duplicate_rows(self):
        for key in ("cpl", "layout", "dnp"):
            with self.subTest(key=key):
                self.data[key].append(self.data[key][0])
                self.assertIn("重复", str(self.result("回退")["blocked"]))
                self.data[key].pop()

    def test_wrong_scope_or_position(self):
        self.data["cpl"][1]["ref"] = "R3"
        self.result("回退")
        del self.data["cpl_scope"]
        mixed = self.result("回退")
        self.assertTrue(mixed["missing"])
        self.data["cpl"][1]["ref"] = "R2"
        self.result("待查")

    def test_explicit_empty_dnp(self):
        self.data["dnp"] = []
        self.data["bom"][1] = {"refs": "R1,R2", "qty": 2}
        self.result("通过")
        del self.data["dnp"]
        self.result("待查")

    def test_no_fitted_rows(self):
        self.data["bom"] = []
        self.result("回退")
        self.data["dnp"] = ["C1", "C2", "R1", "R2"]
        self.result("待查")

    def test_angle_wraparound_and_side(self):
        self.data["cpl"][0]["rotation"] = 630
        self.result("通过")
        self.data["cpl"][0]["rotation"] = 90
        self.result("回退")
        self.data["cpl"][0].update(rotation=270, side="T")
        self.result("回退")

    def test_unknown_frame_no_unfounded_direction_failure(self):
        self.data["cpl"][0].update(side="T", rotation=0)
        self.data["frame"] = "unconfirmed"
        self.assertEqual(self.result("待查")["blocked"], [])
        self.data["bom"][0]["qty"] = 3
        self.assertEqual(len(self.result("回退")["blocked"]), 1)

    def test_shape_and_units(self):
        for bad in ([], None, {}, True, {"layout": [None], "bom": "R1"}):
            self.assertEqual(assess(bad)["decision"], "待查")
        for bad in (True, "0", None, float("inf"), [], 1.5):
            with self.subTest(qty=bad):
                self.data["bom"][1]["qty"] = bad
                self.result("待查")
        self.data["bom"][1]["qty"] = 1
        for bad in (True, "270", float("-inf"), {}):
            self.data["cpl"][0]["rotation"] = bad
            self.result("待查")

    def test_incomplete_bom_or_unknown_conventions(self):
        self.data["bom"][0]["refs"] = "C1-C2"
        self.result("待查")
        self.data["bom"][0]["refs"] = "C1,C2"
        self.data["cpl"][0]["unit"] = "radian"
        self.result("待查")

    def test_cli_codes_and_duplicate_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "case.json"
            original = json.dumps(self.data)
            self.data["bom"][1]["refs"] = "R2"
            duplicate = '{"dnp": [],' + original[1:]
            for code, payload in enumerate((original, json.dumps(self.data), duplicate)):
                path.write_text(payload, encoding="utf-8")
                result = subprocess.run(
                    [sys.executable, "-B", str(ROOT / "scripts/population.py"), str(path), "--json"],
                    capture_output=True, text=True)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertEqual(json.loads(result.stdout)["decision"], ("通过", "回退", "待查")[code])

    def test_known_missing_ref_and_unknown_other_ref(self):
        self.data["cpl"].pop()
        self.data["layout"].append({"ref":None,"side":"T","rotation":0})
        r = self.result("回退")
        self.assertIn("R1",str(r["blocked"]))
        self.assertTrue(r["missing"])

    def test_decimal_tolerance_not_binary_roundoff(self):
        self.data["layout"][0]["rotation"] = 0.1
        self.data["cpl"][2]["rotation"] = 360.100001
        self.result("通过")
        self.data["cpl"][2]["rotation"] = 360.1000011
        self.result("回退")
