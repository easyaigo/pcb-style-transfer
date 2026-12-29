from pathlib import Path
import json,shutil,sys,unittest,subprocess,tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from board_report import checked,render,SAMPLES

class Report(unittest.TestCase):
    def test_all_snapshots(self):
        for n in ('wide','compact','custom','near'):
            r,b=checked(SAMPLES/n)
            self.assertFalse(r['bench_verified'])
            self.assertNotIn('verified_gerber',r)
            self.assertIn('未重新解析',render(r,b))
            self.assertEqual(len(r['evidence']),9 if n in ('compact','near') else 8)
    def corrupt(self,stage,fn):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'copy'
            shutil.copytree(SAMPLES/'near',p)
            f=p/(stage+'.json')
            data=json.loads(f.read_text())
            fn(data)
            f.write_text(json.dumps(data))
            with self.assertRaises(ValueError):checked(p)
    def test_import(self):
        self.corrupt('prepare',lambda x:x.update(imported=False))
    def test_missing_layers(self):
        self.corrupt('prepare',lambda x:x.update(layers=[]))
    def test_bool_ratlines(self):
        self.corrupt('recheck',lambda x:x.update(ratlines=False))
    def test_bool_vias(self):
        self.corrupt('recheck',lambda x:x.update(vias=False))
    def test_bool_layer(self):
        self.corrupt('recheck',lambda x:x.update(stack=[True,15,16,2]))
    def test_raw_drc(self):
        self.corrupt('challenge',lambda x:x['observed']['issues'][0]['list'][0]['list'][0]
                     ['explanation']['errData'].update(minDistance=8))
    def test_existing_output(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'test.html'
            out.write_text('keep')
            p=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/board_report.py'),
                '--snapshot',str(SAMPLES/'compact'),'--out',str(out)],capture_output=True)
            self.assertEqual(p.returncode,1)
            self.assertEqual(out.read_text(),'keep')
