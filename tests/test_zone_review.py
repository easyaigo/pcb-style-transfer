from pathlib import Path
import sys,json,unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from zone_review import review_zones
class Zones(unittest.TestCase):
    def setUp(self):
        d=ROOT/'examples/captured/compact'
        self.p,self.b=[json.loads((d/(n+'.json')).read_text()) for n in ['profile','recheck']]
    def test_each_layer(self):
        result=review_zones(self.p,self.b)
        self.assertEqual([r['layer'] for r in result],[1,15,16,2])
        self.assertTrue(all(r['min_pad_margin_mil']==135 for r in result))
    def test_outside(self):
        self.b['layout']['C81']['pins'][1][2]=810
        with self.assertRaisesRegex(ValueError,'地脚中心'):review_zones(self.p,self.b)
    def test_overlap(self):
        self.b['pours'][1][2]['polygon'][3]+=105
        with self.assertRaisesRegex(ValueError,'层 15 间隔 -5'):review_zones(self.p,self.b)
    def test_duplicate(self):
        self.b['pours'][1]=self.b['pours'][0]
        with self.assertRaisesRegex(ValueError,'重复'):review_zones(self.p,self.b)
