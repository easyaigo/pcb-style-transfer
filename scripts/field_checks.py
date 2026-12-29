"""Apply a shared board review plan before scoring any layout preference."""
from typing import NamedTuple

import access_review
import mode_review
import population

# Expectations belong to the board, observations to a single candidate.
RULES = {
    'access': (access_review.assess,
               {'unit','part','required_direction','travel','clearance','expected','empty_confirmed'},
               {'actual_direction','moving','obstacles'}, ['plug','badge','forest']),
    'population': (population.assess, {'dnp','cpl_scope','expected_refs'},
                   {'layout','bom','cpl','frame'}, ['populate','modelh']),
    'modes': (mode_review.assess, {'pins','expected','required_modes'}, {'observed'}, ['nc','debug','benchpod']),
}


class Plan(NamedTuple):
    active: bool
    rules: dict
    keys: tuple
    gaps: tuple


def prepare(board, required=()):
    """Collect requirements once. An omission must never benefit the least documented candidate."""
    active = bool(required) or 'review_plan' in board
    gaps = []
    keys = set(required)
    if 'reviews' in board:
        gaps.append('reviews 必须按候选分别提供')
    for other in board.get('candidates', []):
        if 'review_plan' in other:
            gaps.append('review_plan 必须放在板级，不能由候选自行声明')
        if 'reviews' in other:
            active = True
            if isinstance(other['reviews'],dict):
                keys.update(other['reviews'])
    active = active or bool(gaps)
    plan = board.get('review_plan')
    if not isinstance(plan, dict) or not plan:
        if active:
            gaps.append('缺少独立 review_plan')
        plan = {}
    return Plan(active, plan, tuple(sorted(keys.union(plan))), tuple(dict.fromkeys(gaps)))


def apply(prepared, candidate, result):
    """Record evidence gaps alongside any conflicts that still can be established."""
    blocked = result['blocked']
    gaps = result['missing']
    result['reviews'] = {}
    if not prepared.active:
        return
    plan = prepared.rules
    gaps.extend(prepared.gaps)
    evidence = candidate.get('reviews')
    if not isinstance(evidence, dict):
        gaps.append('缺少本候选 reviews')
        evidence = {}
    for key in prepared.keys:
        if key not in RULES:
            gaps.append('未知检查项 '+key)
            continue
        audit, rule_keys, data_keys, ids = RULES[key]
        rule, actual = plan.get(key), evidence.get(key)
        if not isinstance(rule, dict) or not rule:
            gaps.append(key+' 缺独立设计要求')
            continue
        if not isinstance(actual, dict):
            gaps.append(key+' 缺候选证据')
            continue
        # No candidate may supply its own limits or substitute precomputed flags.
        unknown = sorted((rule.keys()-rule_keys) | (actual.keys()-data_keys))
        if unknown:
            gaps.append(key+' 字段位置不符或未识别 '+', '.join(unknown))
        data = {k:rule[k] for k in rule_keys if k in rule}
        data.update({k:actual[k] for k in data_keys if k in actual})
        refs = data.pop('expected_refs', None)
        detail = audit(data)
        if key == 'population':
            if (not isinstance(refs,list) or not refs or not all(map(population.valid_ref, refs))
                    or len(set(refs)) != len(refs)):
                detail['missing'].append('需要独立的预期版图位号清单 expected_refs')
            elif isinstance(data.get('layout'),list):
                seen = [r.get('ref') for r in data['layout'] if isinstance(r,dict)]
                valid = {r for r in seen if population.valid_ref(r)}
                xy = candidate.get('xy_mm')
                if isinstance(xy,dict):
                    for ref in sorted(xy.keys() - set(refs)):
                        detail['missing'].append('版图清单未覆盖候选位号 '+ref)
                modes = plan.get('modes')
                if isinstance(modes,dict) and isinstance(modes.get('pins'),list):
                    components = {p.split('.')[0] for p in modes['pins'] if isinstance(p,str)}
                    for ref in sorted(components - set(refs)):
                        detail['missing'].append('模式表位号未在版图范围内 '+ref)
                    dnp = rule.get('dnp')
                    if isinstance(dnp,list):
                        for ref in sorted(components.intersection(r for r in dnp if isinstance(r,str))):
                            detail['missing'].append('空贴位参与模式核对，需确认仅查焊盘还是依赖器件 '+ref)
                for ref in sorted(valid - set(refs)):
                    detail['blocked'].append('非预期版图位号 '+ref)
                if len(valid) == len(data['layout']):
                    for ref in sorted(set(refs) - valid):
                        detail['blocked'].append('版图遗漏位号 '+ref)
        if unknown:
            detail['missing'].append('检查字段归属和拼写')
        detail['decision'] = '回退' if detail['blocked'] else '待查' if detail['missing'] else '通过'
        detail['case_ids'] = ids
        result['reviews'][key] = detail
        blocked.extend(key+' / '+m for m in detail['blocked'])
        gaps.extend(key+' / '+m for m in detail['missing'])
