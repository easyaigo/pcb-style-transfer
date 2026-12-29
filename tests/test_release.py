import sys,json,unittest,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import trial

class Release(unittest.TestCase):
    def test_partial(self):
        p=trial.read(trial.DEFAULT)
        b=trial.read(ROOT/'examples/04_partial.json')
        self.assertEqual(trial.run(b,p)['selected'],'B')
        self.assertFalse(trial.run(b,p)['zero_ratlines'])
        for enabled in [True,False]:
            self.assertIsNone(trial.run(b,p,enabled,True)['selected'])
    def test_reopened_fail(self):
        b=trial.read(ROOT/'examples/01_choice.json')
        b['candidates'][1]['reopen']['ratlines']=1
        r=trial.run(b,trial.read(trial.DEFAULT),release=True)
        self.assertEqual(r['selected'],'A')
        self.assertFalse(r['bench_verified'])
    def test_return_codes(self):
        for key,code in [('01_choice',0),('02_reject',1),('03_review',2),('04_partial',1)]:
            p=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/trial.py'),
                str(ROOT/'examples'/(key+'.json')),'--json','--release'],capture_output=True,text=True)
            self.assertEqual(p.returncode,code)
            self.assertEqual(json.loads(p.stdout)['purpose'],'交付复核')
