from pathlib import Path
import sys,json,unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from fault_review import verify_fault,norm
class Fault(unittest.TestCase):
    def setUp(self):
        d=ROOT/'examples/captured/compact'
        self.t,self.b=[norm(json.loads((d/(n+'.json')).read_text())) for n in ('challenge','verify')]
        self.item=self.t['observed']['issues'][0]['list'][0]['list'][0]
    def test_correct_pair(self):
        verify_fault(self.t,self.b,'J5')
    def test_wrong_port(self):
        with self.assertRaisesRegex(ValueError,'目标不符'):verify_fault(self.t,self.b,'J6')
    def test_nonzero(self):
        self.item['explanation']['param']['minDistance']='2mil'
        with self.assertRaisesRegex(ValueError,'目标不符'):verify_fault(self.t,self.b,'J5')
    def test_missing_fill(self):
        self.t['restored']['filled']=7
        with self.assertRaisesRegex(ValueError,'filled'):verify_fault(self.t,self.b,'J5')
    def test_other_fault(self):
        self.t['observed']['issues'].append({'name':'Other'})
        with self.assertRaisesRegex(ValueError,'clearance issue'):verify_fault(self.t,self.b,'J5')
