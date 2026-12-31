"""4 mil grid tests using only synthetic traces and pads."""
import unittest

try:
    from route_metrics import Routes
except ModuleNotFoundError:
    from scripts.route_metrics import Routes


def pin(x, y=0, layer=1, **fields):
    p = dict(X=x, Y=y, Layer=layer, Net='S', PadNumber=1, Pad=['RECT', 10, 12])
    p.update(fields)
    return {'pins': [p]}


def line(x=0, u=100, layer=1, y=0, net='S'):
    return [net, layer, x, y, u, y, 5]


def snapshot(lines=None, **parts):
    layout = {'A': pin(-1), 'B': pin(102)}
    layout.update(parts)
    return dict(layout=layout, copper_layers=[1, 15, 16, 2],
                lines=[line()] if lines is None else lines, vias=[])


class GridContacts(unittest.TestCase):
    def measure(self, d):
        routes = Routes(d)
        default = routes.path('A.1', 'B.1')
        p = routes.path('A.1', 'B.1', grid=True)
        self.assertEqual(p, routes.path('B.1', 'A.1', grid=True))
        self.assertEqual(routes.path('A.1', 'B.1'), default)
        self.assertEqual(set(default), {'net', 'direct_mm', 'path_mm', 'status', 'vias'})
        return p

    def unavailable(self, d, mode='no_unique_terminal'):
        p = self.measure(d)
        self.assertEqual(p['mode'], mode)
        for field in ('path_mm', 'added_mm', 'trace_mm', 'terminals', 'vias'):
            self.assertIsNone(p[field])

    def test_strict_is_default_and_takes_priority(self):
        self.assertIsNone(Routes(snapshot()).path('A.1', 'B.1')['path_mm'])
        p = self.measure(snapshot(A=pin(0), B=pin(100)))
        self.assertEqual(p['mode'], 'original_graph')
        self.assertEqual((p['path_mm'], p['trace_mm'], p['added_mm']), (2.54, 2.54, 0))
        self.assertIsNone(p['terminals'])

    def test_endpoints_and_units(self):
        p = self.measure(snapshot())
        self.assertEqual((p['mode'], p['status']), ('grid_terminal', 'ok'))
        self.assertEqual((p['trace_mm'], p['added_mm'], p['path_mm']), (2.54, .0762, 2.6162))
        self.assertEqual(p['vias'], 0)
        for alias, x, gap in [('A.1', 0, 1), ('B.1', 100, 2)]:
            t = p['terminals'][alias]
            self.assertEqual((t['kind'], t['layer'], t['xy_mil']), ('endpoint', 1, (x, 0)))
            self.assertEqual((t['gap_mil'], t['gap_mm']), (gap, gap*.0254))

    def test_two_projections_split_one_trace(self):
        p = self.measure(snapshot(A=pin(24, 1), B=pin(72, -2)))
        self.assertEqual(p['trace_mm'], 1.2192)
        self.assertEqual(p['path_mm'], 1.2954)
        self.assertEqual(p['terminals']['A.1']['xy_mil'], (24, 0))
        self.assertTrue(all(t['kind'] == 'projection' for t in p['terminals'].values()))

    def test_cap_is_per_pad(self):
        p = self.measure(snapshot(A=pin(-3), B=pin(103)))
        self.assertEqual(p['added_mm'], .1524)
        self.unavailable(snapshot(A=pin(-3.001), B=pin(100)))

    def test_shape_and_rotation_conservative(self):
        for form in ('RECT', 'OVAL', 'ELLIPSE'):
            for angle in (0, 45, 90):
                self.unavailable(snapshot(A=pin(-2, Pad=[form, 40, 3], Rotation=angle)))
                p = self.measure(snapshot(A=pin(-2, Pad=[form, 40, 5], Rotation=angle)))
                self.assertEqual(p['mode'], 'grid_terminal')
        for shape in (None, [], ['CUSTOM', 10, 12], ['RECT', 0, 12], ['OVAL', float('nan'), 10]):
            self.unavailable(snapshot(A=pin(-1, Pad=shape)))

    def test_unrelated_layers_and_nets(self):
        self.unavailable(snapshot([line(net='OTHER'), line(layer=2)]))
        self.unavailable(snapshot(A=pin(-1, Net='OTHER')), 'different_net')
        self.unavailable(snapshot(A=pin(-1, layer=12, Metallization=False)), 'unknown_layer')

    def test_no_virtual_layer_change(self):
        d = snapshot([line(0, 40), line(40, 100, 2)], B=pin(102, layer=2))
        self.unavailable(d, 'no_explicit_path')
        d['vias'] = [['S', 40, 0, 8, 16, 1, 15]]
        self.unavailable(d, 'no_explicit_path')
        d['vias'] = [['S', 40, 0, 8, 16]]
        p = self.measure(d)
        self.assertEqual((p['path_mm'], p['vias']), (2.6162, 1))
        self.assertEqual(p['terminals']['B.1']['layer'], 2)

    def test_only_requested_pads_and_no_gap_bridging(self):
        d = snapshot([line(0, 48), line(52, 100)], C=pin(50))
        self.unavailable(d, 'no_explicit_path')
        self.unavailable(snapshot([line(0, 48), line(48.01, 100)]), 'no_explicit_path')

    def test_tied_projections_and_shared_corner(self):
        self.unavailable(snapshot([line(y=0), line(y=4)], A=pin(12, 2)))
        p = self.measure(snapshot([line(0, 36), line(36, 100)], A=pin(36, 1)))
        self.assertEqual(p['terminals']['A.1']['xy_mil'], (36, 0))

    def test_no_retry_on_more_distant_disconnected_trace(self):
        d = snapshot([line(0, 52), line(0, 100, y=4)], A=pin(20, 1), B=pin(102, 4))
        self.unavailable(d, 'no_explicit_path')



class ExplicitGrid(unittest.TestCase):
    def test_grid_validation_and_opt_in(self):
        from pathlib import Path
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
        from pin_review import Board
        d = snapshot()
        self.assertIsNone(Board(d).measure('A.1', 'B.1')['path_mm'])
        self.assertAlmostEqual(Board(d, grid=True).measure('A.1', 'B.1')['added_mm'], 3*.0254)
        d['lines'][0][4] += 1
        with self.assertRaises(ValueError):
            Board(d, grid=True)


if __name__ == '__main__':
    unittest.main()
