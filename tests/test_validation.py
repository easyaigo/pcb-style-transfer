import json
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from validation import validate_profile, copper_shapes, norm, track_lengths

class Guard(unittest.TestCase):
    def setUp(self):
        self.cfg=json.loads((ROOT/"references/style.json").read_text())
        self.lines=[[n,1,1,1,2,2,12] for n in ("IN_A","OUT_A","IN_B","OUT_B")]

    def test_profile(self):
        validate_profile(self.cfg,False)
        for k,v in (("style",1),("trackMil",0),("splitGapMil",12),("edgeMil",False)):
            with self.subTest(k=k),self.assertRaises(ValueError):
                validate_profile({**self.cfg,k:v},False)

    def test_lock_corridor(self):
        self.cfg["groups"][1]["center"]=800
        with self.assertRaises(ValueError):
            validate_profile(self.cfg,False)

    def test_track_constraints(self):
        self.assertEqual(len(track_lengths(self.lines,12)),4)
        for bad in (["IN_A",2,1,1,2,2,12], ["IN_A",1,1,1,3,2,12],
                    ["IN_A",1,1,1,2,2,8],["GND_A",1,1,1,2,2,12]):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                track_lengths(self.lines+[bad],12)

    def test_pours(self):
        shapes=copper_shapes(self.cfg)
        self.assertEqual(len(shapes),8)
        for layer in [1,2,15,16]:
            a,b=[(n,p["polygon"]) for n,i,p in shapes if i==layer]
            self.assertEqual([a[0],b[0]],["GND_A","GND_B"])
            self.assertEqual(b[1][1]-a[1][1]-a[1][3],100)

    def test_roundtrip(self):
        self.assertEqual(norm({"xy":[1200,339.99999999999994]}),{"xy":[1200,340]})
        self.assertNotEqual(norm(339.99),340)
