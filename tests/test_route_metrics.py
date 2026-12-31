"""Synthetic fixtures only. Run with python3 -B test_route_metrics.py."""
import math
import unittest

try:
    from route_metrics import Routes
except ModuleNotFoundError:
    from scripts.route_metrics import Routes


def part(x, y=0, layer=1, net='S', **extra):
    return dict(X=x, Y=y, Layer=layer, pins=[
        dict(X=x, Y=y, Layer=layer, Net=net, PadNumber=1, **extra)])


def track(x, y, u, v, layer=1, net='S'):
    return [net, layer, x, y, u, v, 6]


def snapshot(lines, vias=(), **parts):
    layout = {'A': part(0), 'B': part(100)}
    layout.update(parts)
    return dict(layout=layout, lines=lines, vias=vias, copper_layers=[1, 15, 16, 2])


class TestRoutes(unittest.TestCase):
    def measure(self, d, status='ok'):
        obj = Routes(d)
        p = obj.path('A.1', 'B.1')
        self.assertEqual(p, obj.path('B.1', 'A.1'))
        self.assertEqual(p['status'], status)
        if status == 'ok':
            self.assertEqual(p['net'], 'S')
            self.assertGreaterEqual(p['path_mm'], p['direct_mm'])
        else:
            self.assertIsNone(p['path_mm'])
            self.assertIsNone(p['vias'])
        return p

    def test_branch_end_and_mid_segment_pad(self):
        d = snapshot([track(150, 0, -50, 0), track(50, 50, 50, 0)], B=part(50, 50))
        p = self.measure(d)
        self.assertEqual(p['direct_mm'], round(math.hypot(50, 50)*.0254, 5))
        self.assertEqual((p['path_mm'], p['vias']), (2.54, 0))

    def test_same_layer_crossing_and_collinear_overlap(self):
        d = snapshot([track(-30, 0, 100, 0), track(40, -70, 40, 60)], B=part(40, 60))
        self.assertEqual(self.measure(d)['path_mm'], 2.54)
        d = snapshot([track(0, 0, 75, 0), track(100, 0, 25, 0), track(100, 0, 25, 0)])
        self.assertEqual(self.measure(d)['path_mm'], 2.54)

    def test_diagonal_decimal_t_junction(self):
        d = snapshot([track(-7.24, -7.24, 66.45, 66.45), track(40.1, 40.1, 40.1, 60.1)],
                     B=part(40.1, 60.1))
        self.assertEqual(self.measure(d)['path_mm'], round((40.1*math.sqrt(2)+20)*.0254, 5))

    def test_layer_crossing_needs_matching_via(self):
        d = snapshot([track(-30, 0, 100, 0), track(40, -70, 40, 60, 2)], B=part(40, 60, 2))
        self.measure(d, 'no_explicit_path')
        d['vias'] = [['OTHER', 40, 0, 8, 18]]
        self.measure(d, 'no_explicit_path')
        d['vias'] = [['S', 40, 0, 8, 18]]
        p = self.measure(d)
        self.assertEqual((p['path_mm'], p['vias']), (2.54, 1))

    def test_blind_and_stacked_vias_use_physical_layer_order(self):
        d = snapshot([track(0, 0, 50, 0), track(50, 0, 100, 0, 2)],
                     [['S', 50, 0, 8, 18, 16, 1]], B=part(100, 0, 2))
        self.measure(d, 'no_explicit_path')
        d['vias'].append(['S', 50, 0, 8, 18, 16, 2])
        self.assertEqual(self.measure(d)['vias'], 2)
        d['vias'] = [['S', 50, 0, 8, 18, 1, None]]
        self.measure(d, 'unknown_layer')

    def test_no_via_count_for_plated_pin(self):
        d = snapshot([track(0, 0, 50, 0), track(50, 0, 100, 0, 2)],
                     B=part(100, 0, 2), C=part(50, 0, 12, Metallization=True))
        self.assertEqual(self.measure(d)['vias'], 0)
        d['layout']['C'] = part(50, 0, 12, Metallization=False)
        self.measure(d, 'unknown_layer')
        d['layout']['C'] = part(50, 0, 12, Metallization=True, Hole=None)
        self.measure(d, 'unknown_layer')
        p = Routes(d).path('A.1', 'C.1')
        self.assertEqual(p['status'], 'unknown_layer')
        self.assertIsNone(p['path_mm'])

    def test_plated_terminal_and_unused_via_do_not_count(self):
        d = snapshot([track(0, 0, 100, 0, 2)], [['S', 70, 0, 8, 18]],
                     A=part(0, 0, 12, Metallization=True), B=part(100, 0, 2))
        self.assertEqual(self.measure(d)['vias'], 0)

    def test_shortest_length_then_fewer_vias(self):
        d = snapshot([track(0, 0, 0, 30), track(0, 30, 100, 30), track(100, 30, 100, 0),
                      track(0, 0, 100, 0, 2)], [['S', 0, 0, 8, 18], ['S', 100, 0, 8, 18]])
        p = self.measure(d)
        self.assertEqual((p['path_mm'], p['vias']), (2.54, 2))
        d['lines'].append(track(0, 0, 100, 0))
        self.assertEqual(self.measure(d)['vias'], 0)

    def test_pad_rounding_never_fills_a_track_gap(self):
        d = snapshot([track(.1, 0, 100, 0)])
        self.assertEqual(self.measure(d)['path_mm'], 2.54)
        d['lines'] = [track(0, 0, 49.99, 0), track(50, 0, 100, 0)]
        self.measure(d, 'no_explicit_path')
        d['lines'] = [track(.16, 0, 100, 0)]
        self.measure(d, 'no_explicit_path')
        d['lines'] = [track(0, .1, 100, .1), track(0, -.1, 100, -.1)]
        self.measure(d, 'no_explicit_path')

    def test_no_implicit_copper_or_other_net_connection(self):
        d = snapshot([track(0, 0, 100, 0, net='OTHER')])
        d['pours'] = [{'Net': 'S'}]
        self.assertEqual(self.measure(d, 'no_explicit_path')['direct_mm'], 2.54)
        d['layout']['B'] = part(100, net='OTHER')
        self.measure(d, 'different_net')
        d['layout']['B'] = part(100, net='')
        self.measure(d, 'unassigned_net')

    def test_duplicate_and_missing_terminals(self):
        d = snapshot([])
        d['layout']['B']['pins'] *= 2
        self.measure(d, 'ambiguous_pin')
        del d['layout']['B']
        self.measure(d, 'missing_pin')

    def test_invalid_input(self):
        for d in (snapshot([track(float('nan'), 0, 100, 0)]),
                  dict(snapshot([]), copper_layers=[1, 1]),
                  snapshot([], [['S', 10, 0, 12, 10]])):
            with self.assertRaises(ValueError):
                Routes(d)


if __name__ == '__main__':
    unittest.main()
