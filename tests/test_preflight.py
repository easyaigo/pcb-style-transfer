import json,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from run import Run
from validation import load_profile,validate_profile

class Preflight(unittest.TestCase):
    def test_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'p.json'
            f.write_text('{"style":true,"style":false}')
            with self.assertRaisesRegex(ValueError,'重复'):load_profile(f)
    def test_typo_creates_no_workspace(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'new'
            with self.assertRaisesRegex(ValueError,'trackMli'):
                Run(SimpleNamespace(profile=ROOT/'examples/profile_typo.json',out=out))
            self.assertFalse(out.exists())
    def test_preassigned_roles(self):
        p=load_profile(ROOT/'references/style.json')
        p['groups'][0]['caps']=['C1','C1']
        with self.assertRaisesRegex(ValueError,'ambiguous'):validate_profile(p,False)
