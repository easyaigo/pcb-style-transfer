"""Synthetic KiCad fixtures. Neither the tests nor the reader execute PCB content."""
import io
from pathlib import Path
import stat
from types import SimpleNamespace
import unittest
from unittest.mock import patch

try:
    import kicad_layout as kl
except ModuleNotFoundError:
    from scripts import kicad_layout as kl


def read(source):
    raw = source.encode() if isinstance(source, str) else source
    meta = SimpleNamespace(st_mode=stat.S_IFREG, st_size=len(raw))
    with patch.object(Path, 'lstat', return_value=meta), patch.object(
            Path, 'open', return_value=io.BytesIO(raw)) as op:
        result = kl.load('sample.kicad_pcb')
        op.assert_called_once_with('rb')
        return result


def board(body, version='20240108'):
    return read('(kicad_pcb (version ' + version + ')\n' + body + ')')


class TestKiCadLayout(unittest.TestCase):
    def test_old_module_and_forward_index(self):
        d = board('''
        (module Lib:Pkg (layer F.Cu) (at 10.5 20 90)
          (fp_text reference J1 (at 20 20))
          (fp_text value CONN)
          (pad 1 thru_hole rect (at 2 -1 30)(size 1.5 2)(layers *.Cu *.Mask)(net 7 PWR))
          (pad 2 thru_hole circle (at 0 0)(size 1 1)(layers *.Cu)(net 0 ""))
          (pad "" np_thru_hole oval (at -1 1)(size 2 2)(layers *.Cu *.Mask)))
        (segment (start 9.5 18)(end 20 25)(width 0.2)(layer F.Cu)(net 7))
        (net 7 PWR)''', '20171130')
        self.assertEqual(d['version'], 20171130)
        self.assertFalse(d['warnings'])
        self.assertEqual(d['tracks'], [['PWR', 'F.Cu', 9.5, 18, 20, 25, .2]])
        part = d['parts'][0]
        self.assertEqual((part['ref'], part['value'], part['side']), ('J1', 'CONN', 'F'))
        p = part['pads'][0]
        self.assertEqual((p['x'], p['y'], p['net']), (9.5, 18, 'PWR'))
        self.assertEqual((p['type'], p['layer'], p['size'], p['shape']),
                         ('thru_hole', '*.Cu', [1.5, 2], 'rect'))
        self.assertEqual([p['net'] for p in part['pads']], ['PWR', '', ''])

    def test_modern_properties_back_side_and_quoted_number(self):
        d = board('''
        (net 9 "Other")
        (footprint "Custom:Demo (v2)" (at -2 9 -90) (layer "B.Cu")
          (fp_text reference "OLD") (property "Reference" "U1")
          (property "Value" "测试 (A)")
          (pad "A1" smd roundrect (at 3 1 -90)(size 1 2)(layers "B.Cu" "B.Mask")(net "9"))
          (pad "A1" smd rect (at -3 1)(size 1 1)(layers "B.Cu")(net "9")))
        (segment (start -3 12)(end -3 6)(width .25)(layer "B.Cu")(net "9"))
        (segment (start 0 0)(end 1 0)(width .25)(layer "In1.Cu")(net "1V1"))
        ''', '20260206')
        c = d['parts'][0]
        self.assertEqual((c['ref'], c['side'], c['angle'], c['value']), ('U1','B',-90,'测试 (A)'))
        self.assertEqual(c['footprint'], 'Custom:Demo (v2)')
        self.assertEqual([(p['x'], p['y'], p['layer'], p['net']) for p in c['pads']],
                         [(-3, 12, 'B.Cu', '9'), (-3, 6, 'B.Cu', '9')])
        self.assertEqual([t[:2] for t in d['tracks']], [['9', 'B.Cu'], ['1V1', 'In1.Cu']])

    def test_rotation_on_already_flipped_geometry(self):
        d = board('''(footprint "X" (layer "B.Cu")(at 10 20 45)
                     (property "Reference" "D1")
                     (pad "K" smd rect (at 1 2 135)(size .4 .4)(layers "B.Cu")))''')
        p = d['parts'][0]['pads'][0]
        self.assertEqual((p['x'], p['y']), (12.12132, 20.707107))

    def test_quoted_escapes_comments_and_inert_text(self):
        d = read(r'''; test fixture
        (kicad_pcb (version 20241229)
          (footprint "Example" (layer "F.Cu") (at 1 2)
           (property "Reference" "P1")
           (property "Value" "a \"quoted\" ; (via) \\ x")
           (model "file:///not-an-input" (at (xyz 0 0 0)))
           (fp_text user "${SHELL} (segment)"))
          (zone (via) (segment) (footprint foo))
          (arc (start 0 0)(end 1 1)))''')
        self.assertEqual(d['parts'][0]['value'], r'a "quoted" ; (via) \ x')
        self.assertEqual((len(d['parts']), d['segments'], d['vias']), (1, 0, 0))

    def test_only_known_through_vias(self):
        rows = ['(net 1 VCC)']
        for kind, layers in [('', 'F.Cu B.Cu'), ('', 'B.Cu F.Cu'),
                             ('blind','F.Cu In1.Cu'), ('micro','F.Cu B.Cu'),
                             ('(type blind)', 'F.Cu B.Cu'), ('','In1.Cu In2.Cu')]:
            rows.append('(via %s (at 4 9)(size .6)(drill .3)(layers %s)(net 1))' % (kind, layers))
        rows.append('(via (at 0 0)(size .6)(layers F.Cu B.Cu)(net 1))')
        d = board(''.join(rows))
        self.assertEqual((d['segments'], d['vias']), (0, 7))
        self.assertEqual(d['holes'], [['VCC', 4, 9, .3, .6]]*2)
        self.assertTrue(d['warnings'])

    def test_stencil_opening_and_duplicate_ref(self):
        item = '''(footprint D (at 3 4)(layer F.Cu)(property "Reference" "D1")
           (pad "" smd rect (at .2 -.3)(size 1 2)(layers F.Paste)))'''
        d = board(item + item)
        self.assertEqual(len(d['parts']), 2)
        self.assertTrue(any('重复位号' in w for w in d['warnings']))
        p = d['parts'][0]['pads'][0]
        self.assertEqual((p['no'], p['layer'], p['net']), ('', '', ''))

    def test_board_level_explicit_solid_mask_only(self):
        d = board('''
        (gr_poly (pts (xy 1 2)(xy 2 3)(xy 3 1))(fill solid)(layer "F.Mask"))
        (gr_rect (fill yes)(layer F.Mask))
        (gr_circle (layer B.Mask)(fill (type solid)))
        (gr_line (stroke (width .1)(type solid))(layer B.Mask))
        (gr_poly (stroke (type solid))(fill none)(layer B.Mask))
        (gr_poly (fill solid)(layer F.Cu))
        (footprint "D" (property "Reference" "D1")(layer F.Cu)(at 0 0)
          (fp_poly (fill solid)(layer F.Mask))
          (gr_rect (fill solid)(layer B.Mask))
          (pad 1 smd rect (at 0 0)(size 1 1)(layers F.Cu F.Mask)))
        ''')
        self.assertEqual(d['mask_graphics'], {'F.Mask': 2, 'B.Mask': 1})

    def test_missing_or_conflicting_net_stays_unknown(self):
        line = '(segment (start 0 0)(end 2 4)(width .1)(layer F.Cu)(net %s))'
        d = board('(net 5 A)' + line % '7' + line % '5 B')
        self.assertTrue(d['warnings'])
        self.assertEqual([t[0] for t in d['tracks']], ['', ''])

    def test_reject_malformed(self):
        for text in ('', '()', '(table)', '(kicad_pcb', '(kicad_pcb)()',
                     '(kicad_pcb (x "abc))', '(kicad_pcb)\x00',
                     '(kicad_pcb (version bad))',
                     '(kicad_pcb (module X (at nan 2) (layer F.Cu)))',
                     '(kicad_pcb (module X (at 1e200 2) (layer F.Cu)))'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                read(text)

    def test_limits_include_unknown_subtrees(self):
        sample = '(kicad_pcb (zone (a (b (c)))))'
        for key, limit in [('MAX_BYTES', 5), ('MAX_DEPTH', 4),
                           ('MAX_TOKENS', 6), ('MAX_FIELD', 2)]:
            with self.subTest(key=key), patch.object(kl, key, limit), self.assertRaises(ValueError):
                read(sample)
        with patch.object(kl, 'MAX_FORM', 3), self.assertRaises(ValueError):
            board('(net 1 TEST (a))')
        with patch.object(kl, 'MAX_OBJECTS', 1), self.assertRaises(ValueError):
            board('(net 1 TEST)')


if __name__ == '__main__':
    unittest.main()
