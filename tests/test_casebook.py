import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from casebook import catalog, read_json, search


class Lessons(unittest.TestCase):
    def test_scope(self):
        records = catalog()
        public = search(records, source='公开')
        self.assertGreaterEqual(len({r['origin'] for r in public}), 13)
        self.assertTrue(all(r['origin'].startswith('https://') for r in public))
        self.assertEqual({r['stage'] for r in search(records, source='个人')}, {'布局','布线','铺铜','复查'})

    def test_contrasting_returns(self):
        rows = search(catalog(), ['回流'], stage='铺铜')
        self.assertTrue({'islands','genesynth'} <= {r['id'] for r in rows})
        self.assertNotIn('islands', {r['id'] for r in search(rows,source='公开')})

    def test_two_tokens(self):
        self.assertEqual([r['id'] for r in search(catalog(),['usb-c','插拔'])], ['forest'])

    def test_local_extension(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'notes.json'
            row = dict(catalog()[0], id='local', tags=['自定义案例'])
            p.write_text(json.dumps([row]))
            original = p.read_bytes()
            self.assertEqual(search(catalog(p), ['自定义案例']), [row])
            self.assertFalse(search(catalog(), ['自定义案例']))
            self.assertEqual(p.read_bytes(), original)

    def test_invalid_notes(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'notes.json'
            row = catalog()[0]
            for r in [row, dict(row, id='new', stage=''), dict(row,id='new',source='公开'),
                      dict(row,id='new',limit=' '), dict(row,id='new',tags=[1])]:
                p.write_text(json.dumps([r]))
                with self.assertRaises(ValueError):
                    catalog(p)

    def test_strict_json(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'notes.json'
            for raw in ['{"a":1,"a":2}', '1e999','NaN','-Infinity']:
                p.write_text(raw)
                with self.assertRaises(ValueError):
                    read_json(p)

    def test_no_matches(self):
        r = subprocess.run([sys.executable, '-B', str(ROOT/'scripts/casebook.py'), '--json', 'xyz-absent'],
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, json.loads(r.stdout)), (1,[]))
