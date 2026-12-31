from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from open_layout import load, measure, snapshot


def example(kind='thru_hole'):
    text = f"""(kicad_pcb (version 20240108)
      (footprint A (at 0 0)(layer F.Cu)(property "Reference" "Y4")
        (pad 3 smd rect (at 0 0)(layers F.Cu)(net "osc")))
      (footprint B (at 3 4)(layer B.Cu)(property "Reference" "C1")(attr smd dnp)
        (pad 1 smd rect (at 0 0)(layers B.Cu)(net "osc")))
      (footprint C (at 3 0)(layer F.Cu)(property "Reference" "J1")
        (pad 1 {kind} circle (at 0 0)(layers *.Cu)(net "osc")))
      (segment (start 0 0)(end 3 0)(width 0.2)(layer F.Cu)(net "osc"))
      (segment (start 3 0)(end 3 4)(width 0.2)(layer B.Cu)(net "osc")))"""
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/'x.kicad_pcb'
        path.write_text(text)
        return load(path)


class OpenLayoutTest(unittest.TestCase):
    def test_mm_and_layers(self):
        board = example()
        self.assertFalse(snapshot(board)['layout']['C1']['AddIntoBom'])
        row, = measure(board, [('Y4.3', 'C1.1')])
        self.assertEqual((row['direct_mm'], row['path_mm'], row['vias']), (5, 7, 0))

    def test_do_not_bridge_holes(self):
        board = example('np_thru_hole')
        self.assertIsNone(measure(board, [('Y4.3', 'C1.1')])[0]['path_mm'])
        board['holes'].append(['osc', 3, 0, .2, .4])
        self.assertEqual(measure(board, [('Y4.3', 'C1.1')])[0]['vias'], 1)

    def test_duplicate_ref_and_pad(self):
        board = example()
        board['parts'].append(board['parts'][0])
        board['parts'][1]['pads'] *= 2
        rows = measure(board, [('Y4.3', 'J1.1'), ('C1.1', 'J1.1')])
        self.assertEqual([r['status'] for r in rows], ['missing_pin', 'ambiguous_pin'])
