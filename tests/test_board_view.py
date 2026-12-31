"""Self-contained synthetic SVG tests, no browser or project files required."""
import copy
import unittest
from xml.etree import ElementTree as ET

try:
    from board_view import diagram
except ModuleNotFoundError:
    from scripts.board_view import diagram


NS = '{http://www.w3.org/2000/svg}'


def board():
    pads = [
        dict(PadNumber='1', Net='N1', X=0, Y=70, Layer=1, Pad=['OVAL', 16, 30], Rotation=90),
        dict(PadNumber='2', Net='N2', X=0, Y=-70, Layer=2, Pad=['RECT', 24, 28]),
        dict(PadNumber='3', Net='N2', X=100, Y=0, Layer=2, Pad=['ELLIPSE', 25, 25]),
    ]
    return dict(layout={'P': {'pins': pads}}, pads=pads, copper_layers=[1, 15, 16, 2],
                lines=[['N1', 1, 0, 70, 40, 50, 8], ['N2', 2, 0, -70, 100, 0, 8],
                       ['N1', 15, 40, 50, 50, 0, 8], ['N1', 16, 50, 0, 100, 0, 8]],
                vias=[['N1', 40, 50, 8, 16], ['N1', 50, 0, 8, 16, 15, 16]])


class TestBoardView(unittest.TestCase):
    def test_inline_and_repeatable(self):
        d = board()
        before = copy.deepcopy(d)
        svg = diagram(d, ['P.1', 'P.2'])
        self.assertEqual(svg, diagram(d, ['P.1', 'P.2']))
        self.assertEqual(d, before)
        root = ET.fromstring(svg)
        self.assertEqual(root.tag, NS+'svg')
        self.assertEqual(root.get('width'), '100%')
        self.assertTrue(root.get('viewBox'))
        self.assertEqual(root.get('role'), 'img')
        self.assertFalse(any('id' in el.attrib or 'href' in el.attrib for el in root.iter()))
        self.assertEqual(len(ET.fromstring('<div>'+svg+svg+'</div>')), 2)

    def test_layers_net_colours_and_markers(self):
        root = ET.fromstring(diagram(board(), ['P.1', 'P.2']))
        traces = [p for p in root.iter(NS+'path') if p.get('stroke-width') == '5']
        self.assertEqual(len(set(p.get('stroke-dasharray') for p in traces)), 4)
        self.assertEqual(len(set(p.get('stroke') for p in traces)), 2)
        self.assertEqual(sum(p.get('r') == '6.00' for p in root.iter(NS+'circle')), 3)
        self.assertIn('rotate(-90.00)', ET.tostring(root, encoding='unicode'))

    def test_y_increases_upward(self):
        root = ET.fromstring(diagram(board(), ['P.1', 'P.2']))
        ys = {t.text: float(t.get('y')) for t in root.iter(NS+'text')}
        self.assertLess(ys['P.1'], ys['P.2'])

    def test_hole_and_optional_box(self):
        d = board()
        hole = dict(X=0, Y=10, Hole=['ROUND', 100])
        svg = diagram(d, [], hole)
        self.assertIn('Ø 2.54 mm', svg)
        self.assertNotIn('虚框', svg)
        d['layout']['P']['bbox'] = dict(minX=-12, maxX=110, minY=-100, maxY=90)
        svg = diagram(d, ['P.1'], hole)
        self.assertIn('虚框为元件范围示意', svg)
        ET.fromstring(svg)

    def test_offscreen_branch(self):
        d = board()
        d['lines'].append(['N1', 1, 0, 70, 90000, 10, 10])
        self.assertIn('同网延至图外', diagram(d, ['P.1']))

    def test_dense_labels(self):
        d = board()
        pads = [dict(d['pads'][0], PadNumber=i) for i in range(16)]
        d['layout']['P']['pins'] = pads
        root = ET.fromstring(diagram(d, ['P.'+str(i) for i in range(16)]))
        slots = {}
        for node in root.iter(NS+'rect'):
            if node.get('height') == '54':
                slots.setdefault(node.get('x'), []).append(float(node.get('y')))
        self.assertEqual(sum(map(len, slots.values())), 16)
        for labels in slots.values():
            self.assertTrue(all(b-a >= 54 for a, b in zip(labels, labels[1:])))

    def test_escape_untrusted_labels(self):
        d = board()
        key = 'A"><script>alert(1)</script>\x00&'
        d['layout'][key] = d['layout'].pop('P')
        d['pads'][0]['Net'] = '</text><image href="x"/>\x01'
        svg = diagram(d, [key+'.1'])
        self.assertIn('&lt;script&gt;', svg)
        self.assertNotIn('<script', svg)
        self.assertNotIn('<image', svg)
        ET.fromstring(svg)

    def test_invalid_selection_and_coordinates(self):
        d = board()
        for pins in ([], ['missing.0']):
            with self.assertRaises(ValueError):
                diagram(d, pins)
        d['layout']['P']['pins'].append(d['pads'][0])
        with self.assertRaises(ValueError):
            diagram(d, ['P.1'])
        d['pads'][1]['X'] = float('inf')
        with self.assertRaises(ValueError):
            diagram(d, ['P.2'])


if __name__ == '__main__':
    unittest.main()
