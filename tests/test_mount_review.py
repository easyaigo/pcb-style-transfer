import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from mount_review import mounting, module_projection


class MountTests(unittest.TestCase):
    def setUp(self):
        self.c = dict(SupplierId='C22751367', ManufacturerId='B0312S-1WR3',
                      Layer=1, AddIntoBom=True,
                      pins=[dict(PadNumber=i+1, X=i*100, Y=0, Layer=12) for i in range(4)])
        self.h = dict(X=140, Y=130, Hole=['ROUND', 100], Metallization=False)
        self.d = dict(layout={'PS8': self.c}, pads=[self.h])

    def test_strip_not_centered(self):
        self.assertEqual(mounting(self.d)['cards'][0]['level'], '优先复核')
        self.h['Y'] = -130
        self.assertIsNone(module_projection(self.c, self.h))

    def test_rotation(self):
        for p in self.c['pins']:
            p['Y'], p['X'] = p['X'], 0
        self.h.update(X=-130, Y=140)
        self.assertAlmostEqual(module_projection(self.c, self.h)[1], 3.302)

    def test_no_inference_on_other_part_side_or_pitch(self):
        for extra in [dict(SupplierId='C0'), dict(ManufacturerId='other'),
                      dict(Layer=2), dict(AddIntoBom=False)]:
            self.assertIsNone(module_projection(dict(self.c, **extra), self.h))
        self.c['pins'][2]['X'] += 5
        self.assertIsNone(module_projection(self.c, self.h))

    def test_box_tangent_only(self):
        self.c.update(SupplierId='C0', bbox=dict(minX=0, maxX=90, minY=100, maxY=150))
        self.assertEqual(mounting(self.d)['cards'][0]['level'], '待核尺寸')
        self.h['Y'] = 151
        self.assertFalse(mounting(self.d)['cards'])

    def test_plated_or_slotted(self):
        self.h.update(Metallization=True)
        self.assertEqual(mounting(self.d)['round_holes'], 0)
        self.h.update(Metallization=False, Hole=['SLOT', 100, 200])
        self.assertEqual(mounting(self.d)['other_holes'], 1)
        self.assertFalse(mounting(self.d)['cards'])

    def test_same_hole_and_group_translation(self):
        from copy import deepcopy
        from placement_delta import hole_change
        self.c.update(X=150, Y=0, Rotation=0)
        self.d['layout']['U42'] = dict(X=0, Y=40, Layer=1, Rotation=0, pins=[])
        other = deepcopy(self.d)
        c = other['layout']['PS8']
        c.pop('ManufacturerId')
        for item in [c, other['layout']['U42']] + c['pins']:
            item['Y'] -= 200
        card = mounting(self.d)['cards'][0]
        m = hole_change(self.d, other, card)
        self.assertAlmostEqual(m['other'] - m['current'], 5.08)
        self.assertLess(m['current'], 0)
        self.assertGreater(m['other'], 0)
        self.assertEqual(m['companions'], ['U42'])
        c['ManufacturerId'] = 'another part'
        self.assertIsNone(hole_change(self.d, other, card))
        c.pop('ManufacturerId')
        other['pads'][0]['X'] += 10
        self.assertIsNone(hole_change(self.d, other, card))
