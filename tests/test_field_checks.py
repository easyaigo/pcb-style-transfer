from pathlib import Path
import copy
import json
import sys
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import trial
from casebook import catalog
from field_checks import RULES


class ReviewBeforeScore(unittest.TestCase):
    def setUp(self):
        self.board = trial.read(ROOT/'examples/05_assembly.json')
        self.profile = trial.read(trial.DEFAULT)
        self.a, self.b = self.board['candidates']

    def score(self, enabled=True, **kwargs):
        return trial.run(self.board,self.profile,enabled,release=True,**kwargs)

    def test_style_hits_do_not_override_collision(self):
        original = copy.deepcopy(self.board)
        for enabled in (True, False):
            report = self.score(enabled)
            self.assertEqual(report['selected'],'A')
            a,b = report['candidates']
            self.assertGreater(b['style']['hits'],a['style']['hits'])
            self.assertEqual(b['reviews']['access']['decision'],'回退')
            self.assertEqual(b['reviews']['modes']['decision'],'通过')
            self.assertFalse(report['bench_verified'])
        self.assertEqual(self.board,original)

    def test_move_bracket_then_preference_matters(self):
        self.b['reviews']['access']['obstacles'][1]['box'][2] = 5
        self.assertEqual(self.score()['selected'],'B')
        self.assertEqual(self.score(False)['selected'],'A')

    def test_all_evidence_missing_for_one(self):
        del self.a['reviews']
        r = self.score()
        self.assertIsNone(r['selected'])
        self.assertEqual(r['decision'],'待查')

    def test_missing_height_is_not_a_measured_collision(self):
        self.a['reviews']['access']['obstacles'][1]['box'][2] = None
        r = self.score()
        self.assertEqual(r['decision'],'待查')
        self.assertFalse(r['candidates'][0]['blocked'])

    def test_legacy_opt_in(self):
        old = trial.read(ROOT/'examples/01_choice.json')
        self.assertEqual(trial.run(old,self.profile)['selected'],'B')
        x = trial.run(old,self.profile,required=['modes'])
        self.assertIsNone(x['selected'])
        self.assertEqual(x['decision'],'待查')

    def test_no_self_grading(self):
        self.b['reviews']['access']['clearance'] = 0
        self.a['reviews']['modes']['expected'] = {}
        r = self.score()
        self.assertEqual(r['decision'],'待查')
        self.assertEqual(r['candidates'][1]['decision'],'回退')

    def test_shared_plan_not_optional(self):
        del self.board['review_plan']
        self.assertEqual(self.score()['decision'],'待查')

    def test_removed_requirements(self):
        del self.board['review_plan']['access']
        for c in self.board['candidates']:
            del c['reviews']['access']
        self.assertEqual(self.score(required=['access'])['decision'],'待查')

    def test_dnp_and_rail_conflicts_visible_together(self):
        r = self.a['reviews']
        r['population']['bom'][1]['refs'] = 'R2'
        r['modes']['observed']['LOW']['R3.1'] = 'rail:IO_HIGH'
        report = self.score(False)
        self.assertEqual(report['decision'],'回退')
        reasons = str(report['candidates'][0]['blocked'])
        for token in ('R2','R1','R3.1','LOW'):
            self.assertIn(token,reasons)

    def test_missing_physical_position_across_all_exports(self):
        p = self.a['reviews']['population']
        for name in ('layout','cpl'):
            p[name]=[r for r in p[name] if r['ref']!='R1']
        p['bom'].pop(1)
        r = self.score()
        self.assertEqual(r['decision'],'回退')
        self.assertIn('R1',str(r['candidates'][0]['blocked']))

    def test_unsupported_evidence(self):
        for item in (None,[],{'unexpected':True}):
            self.a['reviews']['modes'] = item
            self.assertEqual(self.score()['decision'],'待查')

    def test_real_case_references(self):
        ref = {r['id'] for r in catalog()}
        for row in self.score()['candidates']:
            self.assertEqual(set(row['reviews']),set(RULES))
            for detail in row['reviews'].values():
                self.assertTrue(set(detail['case_ids']) <= ref)

    def test_cli_missing_requirement_code(self):
        p = subprocess.run([sys.executable,'-B',str(ROOT/'scripts/trial.py'),
                            str(ROOT/'examples/01_choice.json'),'--release','--no-style',
                            '--require-review','access','--json'],capture_output=True,text=True)
        self.assertEqual(p.returncode,2)
        self.assertIsNone(json.loads(p.stdout)['selected'])

    def test_removed_plan_cannot_reward_missing_candidate(self):
        del self.board['review_plan']['access']
        del self.b['reviews']['access']
        for enabled in (True,False):
            r = self.score(enabled)
            self.assertIsNone(r['selected'])
            self.assertEqual([c['decision'] for c in r['candidates']],['待查','待查'])

    def test_mode_ref_missing_from_all_assembly_tables(self):
        self.board['review_plan']['population']['expected_refs'].remove('R3')
        p = self.a['reviews']['population']
        for name in ('layout','cpl'):
            p[name]=[r for r in p[name] if r['ref']!='R3']
        p['bom']=[r for r in p['bom'] if r['refs']!='R3']
        r = self.score()
        self.assertIsNone(r['selected'])
        self.assertIn('R3',str(r['candidates'][0]['missing']))

    def test_invalid_pin_does_not_hide_wrong_rail(self):
        self.board['review_plan']['modes']['pins'].append(None)
        self.a['reviews']['modes']['observed']['LOW']['R3.1']='rail:IO_HIGH'
        report=self.score()
        self.assertEqual(report['decision'],'回退')
        self.assertIn('R3.1',str(report['candidates'][0]['blocked']))
        self.assertTrue(report['candidates'][0]['missing'])

    def test_unpopulated_resistor_requires_mode_review(self):
        p = self.board['review_plan']['population']
        p['dnp'].append('R3')
        t = self.a['reviews']['population']
        t['bom'] = [r for r in t['bom'] if r['refs']!='R3']
        self.assertEqual(self.score()['decision'],'待查')

    def test_omissions_across_all_three_sources(self):
        # Remove every subset of 3 chapters x (shared plan, A observations, B observations).
        required = ('access','population','modes')
        for mask in range(512):
            board = copy.deepcopy(self.board)
            plan = board['review_plan']
            a,b = (c['reviews'] for c in board['candidates'])
            for i,k in enumerate(required):
                for j,records in enumerate((plan,a,b)):
                    if mask & (1 << (3*i+j)):
                        del records[k]
            expect = 'A' if all(k in plan and k in a for k in required) else None
            for enabled in (True,False):
                report = trial.run(board,self.profile,enabled,True,required)
                self.assertEqual(report['selected'],expect,(mask,enabled))
