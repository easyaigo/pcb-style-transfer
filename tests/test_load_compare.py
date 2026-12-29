import sys,unittest,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from load_compare import compare,measure,ROOT as CAPTURED
from validation import validate_profile
class Loads(unittest.TestCase):
    def test_geometry(self):
        r=compare(CAPTURED/'compact',CAPTURED/'near')
        a,b=r['before'],r['after']
        self.assertEqual(a['signal_mm'],b['signal_mm'])
        for net,mm in a['branches_mm'].items():
            self.assertAlmostEqual(mm-b['branches_mm'][net],1.016)
            self.assertGreater(b['branches_mm'][net],b['direct_mm'][net])
    def test_mismatched_config(self):
        with self.assertRaisesRegex(ValueError,'参数不同'):
            compare(CAPTURED/'custom',CAPTURED/'near')
    def test_limits(self):
        p=json.loads((ROOT/'references/near.json').read_text())
        for v in (319,381,True,'340'):
            with self.assertRaises(ValueError):validate_profile(dict(p,loadYMil=v),False)
        with self.assertRaises(ValueError):validate_profile(dict(p,style=False),False)
