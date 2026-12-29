import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from trace_audit import audit_traces, SIGNALS


def wire(x, y, u, v, net="IN_A"):
    return [net, 1, x, y, u, v, 12]


class TraceAudit(unittest.TestCase):
    def setUp(self):
        # Four parallel traces, each with two pads along the segment interior.
        self.layout = {}
        self.lines = []
        for i, name in enumerate(SIGNALS):
            self.layout[name] = {"pins": [[str(j), name, x, i*100]
                                          for j, x in enumerate((0, 10, 30, 40))]}
            self.lines.append(wire(40, i*100, 0, i*100, name))

    def check(self):
        return audit_traces(self.layout, self.lines)

    def test_reverse_and_noisy_centres(self):
        self.layout["IN_A"]["pins"][1][3] = 1e-12
        self.assertEqual(self.check()["IN_A"], dict(
            pads=4, branches=0, segments=1, length_mm=1.016))

    def test_branch_touches_segment_interior(self):
        self.layout["IN_A"]["pins"][1][2:] = [10, 10]
        self.lines.append(wire(10, 10, 10, 0))
        self.assertEqual(self.check()["IN_A"]["branches"], 1)

    def test_diagonals_cross_at_half_grid(self):
        self.layout["IN_A"]["pins"] = [[str(i), "IN_A", x, y] for i, (x, y) in
            enumerate(((0, 0), (0, 5.00001), (5.00001, 0), (5.00001, 5.00001)))]
        self.lines[0] = wire(5.00001, 5.00001, 0, 0)
        self.lines.append(wire(0, 5.00001, 5.00001, 0))
        self.assertEqual(self.check()["IN_A"]["branches"], 1)

    def test_gap_despite_matching_total_length_and_pad_count(self):
        self.lines[0] = wire(0, 0, 15, 0)
        self.lines.append(wire(20, 0, 40, 0))
        self.lines.append(wire(0, 0, 0, 5))
        with self.assertRaisesRegex(ValueError, "断路"):
            self.check()

    def test_stubs_islands_and_overlaps(self):
        for extra, why in [(wire(10, 0, 10, 5), "悬空"), (wire(20, 5, 30, 5), "孤立"),
                           (wire(0, 0, 20, 0), "重叠")]:
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, why):
                audit_traces(self.layout, self.lines + [extra])

    def test_foreign_crossing_and_touch(self):
        for y in (100, 120):
            with self.subTest(y=y), self.assertRaisesRegex(ValueError, "异网走线"):
                audit_traces(self.layout, self.lines + [wire(20, 0, 20, y)])

    def test_foreign_pad(self):
        self.layout["extra"] = {"pins": [["1", "GND_A", 22, 0]]}
        with self.assertRaisesRegex(ValueError, "焊盘中心"):
            self.check()

    def test_bad_coordinates_or_layer(self):
        for index, val in [(1, 2), (1, True), (2, float("nan")), (3, 12), (6, 0)]:
            bad = list(self.lines[0])
            bad[index] = val
            with self.subTest(val=val), self.assertRaises(ValueError):
                audit_traces(self.layout, [bad] + self.lines[1:])


if __name__ == "__main__":
    unittest.main()
