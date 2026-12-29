"""Demonstrate the difference between a conflict, missing evidence and a match."""
import copy
from pathlib import Path

import access_review
import mode_review
import population
from casebook import read_json

HERE = Path(__file__).resolve().parents[1] / 'examples' / 'field'


def variants():
    path = read_json(HERE/'access.json')
    for h, label, outcome in [(5,'支架在上方','通过'),(3,'拔出中途包络重叠','回退'),(None,'支架高度未知','待查')]:
        case = copy.deepcopy(path)
        case['obstacles'][1]['box'][2] = h
        yield label, access_review.assess(case), outcome
    assembly = read_json(HERE/'population.json')
    yield '全量坐标含空贴', population.assess(assembly), '通过'
    assembly['bom'][1]['refs'] = 'R2'
    yield '同数误装预留位', population.assess(assembly), '回退'
    assembly['bom'][1]['refs'] = 'R1'
    del assembly['cpl_scope']
    yield '坐标口径未知', population.assess(assembly), '待查'
    modes = read_json(HERE/'modes.json')
    yield '上拉接到固定轨', mode_review.assess(modes), '回退'
    modes['observed']['LOW']['R3.1'] = 'rail:IO_LOW'
    yield '两模式均符合', mode_review.assess(modes), '通过'
    del modes['observed']['HIGH']['J2.2']
    yield '空脚记录遗漏', mode_review.assess(modes), '待查'


if __name__ == '__main__':
    failures = []
    print('合成反例 · 只读演练，未修改 PCB')
    for index, (name, result, expected) in enumerate(variants(),1):
        detail = ' / '.join(result['blocked'] + result['missing'])
        print(f"{index:02}  {name}  {result['decision']}  {detail}".rstrip())
        if result['decision'] != expected:
            failures.append(name)
    if failures or index != 9:
        raise SystemExit('复验不符合预期 '+str(failures))
    print('9/9 个判定符合预期')
