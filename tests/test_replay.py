"""Exercise previous editor logs and red-team incorrect acceptance results locally."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from replay import replay


class Evidence(unittest.TestCase):
    def test_recorded_runs(self):
        for case, expected in (("wide", 70.97602), ("compact", 63.40088), ("custom", 63.40088)):
            with self.subTest(case=case):
                report = replay(case)
                self.assertEqual(report["signal_mm"], expected)
                self.assertEqual(report["ratlines"], [16, 4, 0, 0])

    def mutate(self, stage, update, reason):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "copy"
            shutil.copytree(ROOT / "examples/captured/compact", copy)
            f = copy / (stage + ".json")
            r = json.loads(f.read_text(encoding="utf-8"))
            update(r)
            f.write_text(json.dumps(r), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, reason):
                replay("compact", copy)

    def test_missing_zone(self):
        self.mutate("recheck", lambda r:r["pours"].pop(), "zone contour")

    def test_changed_signal(self):
        self.mutate("recheck", lambda r:r["lines"].pop(), "unexpected geometry")

    def test_unlocked_header(self):
        self.mutate("recheck", lambda r:r["layout"]["J5"].update(fixed=False), "component, lock")

    def test_failed_recovery(self):
        self.mutate("challenge", lambda r:r.update(removed=False), "negative test")

    def test_missing_clearance(self):
        self.mutate("challenge", lambda r:r["observed"].update(issues=[{"name":"unrelated"}]),
                    "clearance issue")

    def test_reopen_fails(self):
        self.mutate("recheck", lambda r:r.update(drc=False), "unresolved DRC")
