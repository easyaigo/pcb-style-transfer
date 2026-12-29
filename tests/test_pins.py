import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from validation import norm
from pin_audit import audit_pins

class Pins(unittest.TestCase):
    def setUp(self):
        folder=ROOT/'examples/captured/compact'
        self.p=json.loads((folder/'profile.json').read_text())
        s=norm(json.loads((folder/'recheck.json').read_text()))
        self.l,self.n=s['layout'],s['nets']
    def test_renumbered_cap(self):
        self.p['groups'][0]['caps'][0]='C109'
        self.l['C109']=self.l.pop('C81')
        self.n={n:[v.replace('C81.','C109.') for v in pins] for n,pins in self.n.items()}
        self.assertIn('C109.1',audit_pins(self.p,self.l,self.n)['IN_A'])
    def test_crossed_return(self):
        self.l['C81']['pins'][1][1]='GND_B'
        with self.assertRaisesRegex(ValueError,'C81.2'):audit_pins(self.p,self.l,self.n)
    def test_rotation(self):
        self.l['C81']['angle']=0
        with self.assertRaisesRegex(ValueError,'方向'):audit_pins(self.p,self.l,self.n)
    def test_missing_map(self):
        self.n['IN_A'].pop()
        with self.assertRaisesRegex(ValueError,'清单'):audit_pins(self.p,self.l,self.n)
