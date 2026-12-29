import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import domain_review as audit


class DomainReview(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(audit.FIXTURE.read_text(encoding="utf-8"))
        self.domains = self.data["domains"]

    def test_six_channels(self):
        result = audit.review(self.data)
        self.assertEqual((result["status"], result["present"]), ("pass", 12))
        self.assertFalse(result["bench_verified"])

    def test_missing_channel_cannot_be_offset_by_spare(self):
        self.domains["BGND_7"] = self.domains.pop("BGND_6")
        result = audit.review(self.data)
        self.assertEqual((result["status"], result["present"]), ("incomplete", 11))

    def test_duplicate_keys_cannot_mask_fault(self):
        with self.assertRaises(ValueError):
            json.loads('{"BGND_1": {"pins": 1}, "BGND_1": {}}', object_pairs_hook=audit.unique_keys)

    def test_wrong_pin_totals_and_split_rail(self):
        self.domains["B12_5"]["pins"] = 8
        self.domains["BGND_5"]["pins"] = 5
        self.domains["B12_6"]["copper_groups"] = 2
        result = audit.review(self.data)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(len(result["faults"]), 3)

    def test_one_sided_external_contact_blocks_even_if_other_data_missing(self):
        self.domains["B12_1"]["other_net_names"] = ["DB15_RETURN"]
        self.domains["BGND_3"].pop("pins")
        result = audit.review(self.data)
        self.assertEqual(result["status"], "blocked")
        self.assertTrue(result["missing"])

    def test_invalid_evidence_is_not_zero(self):
        for key, value in (("copper_groups", True), ("pins", 8.0), ("pins", -1),
                           ("other_net_names", None), ("other_net_names", ""),
                           ("other_net_names", ["BGND_6"])):
            with self.subTest(key=key, value=value):
                sample = copy.deepcopy(self.data)
                sample["domains"]["BGND_6"][key] = value
                result = audit.review(sample, demo_bridge=True)
                self.assertEqual(result["status"], "incomplete")
                self.assertFalse(result["injected"])

    def test_demo_preserves_input(self):
        original = copy.deepcopy(self.data)
        result = audit.review(self.data, demo_bridge=True)
        self.assertTrue(result["injected"])
        self.assertEqual((result["status"], len(result["faults"])), ("blocked", 2))
        self.assertEqual(self.data, original)

    def test_cli_exit_codes(self):
        for option, code in [([], 0), (["--demo-bridge"], 1), ([str(audit.FIXTURE.parent)], 2)]:
            with self.subTest(code=code):
                p = subprocess.run([sys.executable, "-B", str(audit.__file__), "--json"] + option,
                                   capture_output=True, text=True, timeout=10)
                self.assertEqual(p.returncode, code)
                self.assertEqual(audit.CODES[json.loads(p.stdout)["status"]], code)

class CommonReturn(unittest.TestCase):
    def test_independent_count(self):
        d=json.loads(audit.FIXTURE.read_text())
        self.assertEqual(audit.review(d, common_pins=9)['status'],'incomplete')
        d['domains']['GND']=dict(pins=9,copper_groups=1,other_net_names=[])
        self.assertEqual(audit.review(d, common_pins=9)['status'],'pass')
        self.assertEqual(audit.review(d, common_pins=8)['status'],'blocked')
        self.assertEqual(audit.review(d,True,9)['status'],'blocked')
