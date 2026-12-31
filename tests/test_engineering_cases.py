"""Synthetic in-memory fixtures. No board, network access or generated files."""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

try:
    import engineering_cases as ec
except ModuleNotFoundError:
    from scripts import engineering_cases as ec


def sample(direct, length, vias):
    return dict(direct_mm=direct, path_mm=length, vias=vias, ends_mm=[0, 0])


def fixture():
    versions = [dict(id=k, label=label, source='测试数据', evidence_id=k)
                for k, label in [('original', '初始'), ('first', '初改'), ('fork', '分叉')]]
    samples = dict(original=sample(5.3, 6, 0), first=sample(4, 5, 0),
                   fork=dict(direct_mm=4.2, path_mm=4.7, vias=1,
                             ends_mil=[1, 0.5], method='grid_terminal'))
    pins = dict(src='U1.7', dst='R3.1', samples=samples)
    case = dict(id='feedback', topic='电源反馈', refs=['U1', 'R3'], pairs=[pins],
                tradeoff='路径变短且多一个过孔', risk='可能耦合噪声', verify='核实回流并测纹波')
    return dict(schema=1, bench_verified=False, versions=versions, cases=[case])


class EngineeringCases(unittest.TestCase):
    def setUp(self):
        self.data = fixture()
        self.case = self.data['cases'][0]
        self.pair = self.case['pairs'][0]
        self.samples = self.pair['samples']
        self.last = self.samples['fork']

    def run_cli(self, *args, raw=None, status=0):
        stream = StringIO()
        if raw is None:
            raw = json.dumps(self.data)
        with patch.object(Path, 'read_text', return_value=raw), redirect_stdout(stream), redirect_stderr(stream):
            try:
                result = ec.main(list(args))
            except SystemExit as exc:
                result = exc.code
        self.assertEqual(result, status, stream.getvalue())
        return stream.getvalue()

    def invalid(self, data=None):
        with self.assertRaises(ValueError):
            ec.validate(self.data if data is None else data)

    def test_conflict_keeps_signed_deltas_evidence_and_intermediate(self):
        saved = deepcopy(self.data)
        report = json.loads(self.run_cli('--ref', 'u1', '--topic', '反馈', '--trend', 'conflict', '--json'))
        self.assertFalse(report['bench_verified'])
        self.assertNotIn('selected', report)
        self.assertIn('不推荐整板', report['scope'])
        self.assertEqual(report['versions'], saved['versions'])
        row = report['cases'][0]['pairs'][0]
        self.assertEqual(row['delta'], dict(direct_mm=-1.1, path_mm=-1.3, vias=1))
        self.assertEqual(row['samples'], self.samples)
        self.assertEqual(row['trend'], 'conflict')
        self.assertEqual(ec.query(ec.validate(self.data)), report)
        self.assertEqual(self.data, saved)

    def test_improve_regress_unchanged(self):
        self.assertIn('局部改善', self.run_cli('--after', 'first', '--trend', 'improved'))
        self.samples['fork'] = sample(5, 5.7, 2)
        self.assertIn('局部回退', self.run_cli('--before', 'first', '--trend', 'regressed'))
        self.samples['fork'] = dict(self.samples['first'], ends_mm=[0.1, 0])
        self.assertIn('指标不变', self.run_cli('--before', 'first', '--trend', 'unchanged'))

    def test_missing_does_not_convert_to_zero(self):
        self.last.update(path_mm=None, vias=None, ends_mil=[None, None], reason='缺完整路径')
        report = json.loads(self.run_cli('--trend', 'missing', '--json'))
        row = report['cases'][0]['pairs'][0]
        self.assertEqual(row['trend'], 'missing')
        self.assertEqual(row['delta'], dict(direct_mm=-1.1, path_mm=None, vias=None))
        self.assertIn('缺完整路径', self.run_cli())
        self.run_cli('--trend', 'improved', status=1)
        self.last.update(vias=0)
        self.invalid()

    def test_partial_evidence_cannot_hide_known_conflict(self):
        self.last.update(ends_mil=[1, None], reason='终点待复测')
        for t in ('conflict', 'missing'):
            row = json.loads(self.run_cli('--trend', t, '--json'))['cases'][0]['pairs'][0]
            self.assertTrue(row['missing'])
            self.assertEqual(row['trend'], 'conflict')

    def test_nulls_always_need_reasons(self):
        for edit in (dict(vias=None), dict(direct_mm=None), dict(ends_mil=[0, None]),
                     dict(path_mm=None, vias=None), dict(ends_mil=[0, None], reason='  ')):
            with self.subTest(edit=edit):
                self.samples['fork'] = dict(self.last, **edit)
                self.invalid()

    def test_length_bounds_and_units(self):
        self.last.update(path_mm=0.0254, direct_mm=0.0254, ends_mil=[0.5, 0.5])
        ec.validate(self.data)
        self.last.update(ends_mil=[0.5, 0.6])
        self.invalid()
        self.last.update(direct_mm=1.0, ends_mil=[0, 0])
        self.invalid()
        self.last.update(path_mm=0.99999)
        ec.validate(self.data)

    def test_invalid_samples_and_nonpublic_fields(self):
        for edit in (dict(ends_mm=[0, 0]), dict(ends_mil=[]), dict(ends_mil=[-1, 2]),
                     dict(ends_mil=[False, 0]), dict(vias=True), dict(vias=1.0), dict(vias=-1),
                     dict(path_mm=float('nan')), dict(direct_mm=float('inf')), dict(path_mm='5'),
                     dict(method=''), dict(net='TEST'), dict(x=0, y=1), dict(points=[])):
            with self.subTest(edit=edit):
                self.samples['fork'] = dict(self.last, **edit)
                self.invalid()

    def test_invalid_json_numbers_and_duplicate_keys(self):
        for token in ['NaN', 'Infinity', '-Infinity', '1e999', '1e-999']:
            self.assertIn('非有限', self.run_cli(raw='{"value":' + token + '}', status=2))
        self.assertIn('重复', self.run_cli(raw='{"a":{"x":1,"x":2}}', status=2))

    def test_version_and_case_integrity(self):
        for edit in (dict(schema=True), dict(bench_verified=0), dict(bench_verified=True),
                     dict(versions=self.data['versions'][:1]), dict(versions=self.data['versions'] * 2),
                     dict(cases=[]), dict(cases=[self.case, self.case]), dict(layout={})):
            with self.subTest(fields=list(edit)):
                self.invalid(dict(self.data, **edit))
        self.data['versions'][0]['source'] = ' '
        self.invalid()

    def test_pin_pairs_and_required_context(self):
        for edit in (dict(verify=''), dict(tradeoff=None), dict(risk=[]), dict(refs=['U1']),
                     dict(refs=['U1', 'u1', 'R3']), dict(pairs=[]),
                     dict(pairs=[dict(self.pair, src='U1')]),
                     dict(pairs=[self.pair, dict(self.pair, src='R3.1', dst='U1.7')])):
            with self.subTest(fields=list(edit)):
                self.invalid(dict(self.data, cases=[dict(self.case, **edit)]))

    def test_filter_does_not_bypass_validation(self):
        del self.samples['first']
        self.assertIn('first', self.run_cli('--ref', 'U99', status=2))

    def test_cli_empty_result_and_invalid_ranges(self):
        for flag, arg in [('--ref', 'U10'), ('--topic', '晶体'), ('--trend', 'improved')]:
            self.assertEqual(json.loads(self.run_cli(flag, arg, '--json', status=1))['cases'], [])
        for args in [('--before', 'missing'), ('--after', 'original'),
                     ('--before', 'fork', '--after', 'first'), ('--check', '--ref', 'U1')]:
            self.run_cli(*args, status=2)

    def test_check_and_text_report(self):
        counts = json.loads(self.run_cli('--check', '--json'))
        self.assertEqual(counts, dict(valid=True, bench_verified=False, versions=3, cases=1, pairs=1))
        display = self.run_cli('fixture.json')
        for key in ['tradeoff', 'risk', 'verify']:
            self.assertIn(self.case[key], display)
        self.assertIn('1、0.5 mil', display)
        self.assertIn('直距 -1.1 mm', display)
        self.assertIn('grid_terminal', display)


if __name__ == '__main__':
    unittest.main()
