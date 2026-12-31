#!/usr/bin/env python3
"""Compare supplied PCB candidates offline. No EDA session or design is changed."""
import argparse
import json
import math
from pathlib import Path

from casebook import read_json
from access_review import explain
from field_checks import apply, prepare, RULES

DEFAULT = Path(__file__).resolve().parents[1] / "examples" / "style.json"


class Missing(ValueError):
    """A field does not supply usable evidence."""


def get(d, key, kind=dict):
    if not isinstance(d, dict) or type(d.get(key)) is not kind:
        raise Missing(key)
    x = d[key]
    if (kind is str and not x.strip()) or (kind is int and x < 0):
        raise Missing(key)
    return x


def number(x, key):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise Missing(key)
    return x


def unique(xs, key):
    if not xs or not all(type(x) is str and x.strip() for x in xs) or len(set(xs)) != len(xs):
        raise Missing(key)
    return xs


def xy(snapshot, name):
    p = get(get(snapshot, 'xy_mm'), name, list)
    if len(p) != 2:
        raise Missing(name)
    return tuple(number(x, name) for x in p)


def mapped(board, names):
    return unique([get(get(board, 'roles'), n, str) for n in names], '角色映射冲突')


def measure(board, proposal, profile):
    if get(board, 'scope', str) != get(profile, 'scope', str):
        raise Missing('适用条件不匹配')
    p, r = get(profile, 'placement'), get(profile, 'routing')
    loads = unique(get(p, 'nearby_roles', list), 'nearby_roles')
    nets = unique(get(r, 'net_roles', list), 'net_roles')
    names = mapped(board, [get(p, 'anchor_role', str)] + loads + nets)
    anchor, companions, keys = names[0], names[1:len(loads)+1], names[len(loads)+1:]
    limit = number(p.get('max_center_distance_mm'), 'max_center_distance_mm')
    if limit <= 0:
        raise Missing('max_center_distance_mm')
    center = xy(proposal, anchor)
    distances = [math.dist(center, xy(proposal, name)) for name in companions]
    layer, via_limit = get(r, 'preferred_layer', str), get(r, 'max_vias_per_net', int)
    hits = sum(d <= limit for d in distances)
    vias = 0
    routes = []
    for net in keys:
        path = get(get(proposal, 'paths'), net)
        levels = unique(get(path, 'layers', list), net)
        count = get(path, 'vias', int)
        hits += int(levels == [layer]) + int(count <= via_limit)
        vias += count
        routes.append({'net': net, 'layers': levels, 'vias': count})
    return {'hits': hits, 'total': len(companions) + 2 * len(keys),
            'max_mm': round(max(distances), 3), 'vias': vias,
            'placement': {'anchor': anchor, 'distances_mm': dict(zip(companions, distances)),
                          'action': get(p, 'action', str)},
            'routing': {'nets': routes, 'action': get(r, 'action', str)}}


def evaluate(board, proposal, profile, enabled, release=False, plan=None):
    blocked, gaps = [], []
    result = {'id': get(proposal, 'id', str), 'blocked': blocked, 'missing': gaps}

    def check(label, test, message):
        try:
            if not test():
                blocked.append(message)
        except Missing as exc:
            gaps.append(label + '/' + str(exc))

    try:
        before = get(board, 'before')
        locks = unique(get(before, 'locked_refs', list), 'locked_refs')
        for ref in locks:
            check('锁位', lambda: xy(before, ref) == xy(proposal, ref), ref + ' 移位')
    except Missing as exc:
        gaps.append('锁位/' + str(exc))
    try:
        n0 = get(get(board, 'before'), 'ratlines', int)
        n1 = get(proposal, 'ratlines', int)
        result['ratlines'] = [n0, n1]
        if n1 > n0:
            blocked.append('飞线增加')
    except Missing as exc:
        gaps.append(str(exc))
    try:
        base = unique(get(get(board, 'before'), 'copper', list), '基准铜区')
        after = get(proposal, 'copper', list)
        if after:
            unique(after, '候选铜区')
        if set(base) != set(after):
            blocked.append('受保护铜区变化')
    except Missing as exc:
        gaps.append(str(exc))
    if release:
        check('交付', lambda: get(proposal,'ratlines',int)==0, '保存前仍有飞线')
        check('交付', lambda: get(get(proposal,'reopen'),'ratlines',int)==0, '重开后仍有飞线')
    check('回流', lambda: get(proposal, 'return_intact', bool), '回流被切断')
    check('独立铜区', lambda: get(proposal, 'domains_separate', bool), '独立铜区混网')
    check('重开复核', lambda: get(get(proposal, 'reopen'), 'drc', int) == 0, '重开 DRC 非零')
    check('重开复核', lambda: get(get(proposal, 'reopen'), 'erc', int) == 0, '重开 ERC 非零')
    check('重开复核', lambda: get(get(proposal, 'reopen'), 'ratlines', int)
          == get(proposal, 'ratlines', int), '重开飞线计数变化')
    check('重开复核', lambda: get(get(proposal, 'reopen'), 'pin_nets_unchanged', bool),
          '重开引脚网络变化')
    try:
        length = number(proposal.get('length_mm'), 'length_mm')
        if length <= 0:
            raise Missing('length_mm')
        result['length_mm'] = length
    except Missing as exc:
        gaps.append(str(exc))
    try:
        result['style'] = measure(board, proposal, profile)
    except Missing as exc:
        if enabled:
            gaps.append('风格证据/' + str(exc))
    apply(plan if plan is not None else prepare(board), proposal, result)
    result['decision'] = '回退' if blocked else '待查' if gaps else '可选'
    return result


def run(board, profile, enabled=True, release=False, required=()):
    candidates = get(board, 'candidates', list)
    unique([get(c, 'id', str) for c in candidates], '候选编号')
    plan = prepare(board, required)
    results = [evaluate(board, c, profile, enabled, release, plan) for c in candidates]

    def rank(row):
        base = [row['ratlines'][1]]
        if enabled:
            m = row['style']
            base += [-m['hits'], m['vias'], m['max_mm']]
        return base + [row['length_mm'], row['id']]

    winner = min((row for row in results if row['decision'] == '可选'), key=rank, default=None)
    decision = '推荐' if winner else '待查' if any(row['missing'] and not row['blocked']
                                                for row in results) else '回退'
    return {'required_reviews':list(plan.keys),
            'mode': '离线候选评估', 'purpose': '交付复核' if release else '试布',
            'zero_ratlines': winner['ratlines'][1] == 0 if winner else None,
            'bench_verified': False, 'style_enabled': enabled,
            'decision': decision, 'selected': winner['id'] if winner else None, 'candidates': results}


def brief(report):
    print(report['purpose'] + ' / 离线评估    个人风格' + ('开启' if report['style_enabled'] else '关闭'))
    for row in report['candidates']:
        parts = [row['id'], row['decision']]
        if 'ratlines' in row:
            parts.append('飞线 %s→%s' % tuple(row['ratlines']))
        if row['decision'] == '可选':
            if 'style' in row:
                m = row['style']
                parts.extend(['最远 %g mm' % m['max_mm'], '过孔 %d' % m['vias'],
                              '命中 %d/%d' % (m['hits'], m['total'])])
            parts.append('总长 %g mm' % row['length_mm'])
        else:
            if 'style' in row:
                parts.append('偏好命中 %d/%d' % (row['style']['hits'],row['style']['total']))
            parts += row['blocked'] + ['缺证据 ' + x for x in row['missing']]
        print('  '.join(parts))
        for key, detail in row['reviews'].items():
            print('   ',key,detail['decision'],'· 案例',', '.join(detail['case_ids']))
            if key == 'access':
                for check in detail.get('checks', []):
                    if explain(check):
                        print('      ' + explain(check))
    print(' '.join(x for x in (report['decision'], report['selected']) if x) + '  /  未修改 PCB')


    if report['zero_ratlines'] is False:
        print('仅供继续试布，剩余飞线未清零。')

def read(path):
    return read_json(path)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('case')
    cli.add_argument('--profile', default=DEFAULT)
    cli.add_argument('--no-style', action='store_true')
    cli.add_argument('--release', action='store_true',
                     help='交付复核，保存与重开均须零飞线，回退或待查返回非零')
    cli.add_argument('--require-review', action='append', choices=sorted(RULES), default=[],
                     help='独立要求某项复核，可重复传入。缺少要求或证据时不推荐')
    cli.add_argument('--json', action='store_true')
    args = cli.parse_args()
    try:
        report = run(read(args.case), read(args.profile), not args.no_style, args.release, args.require_review)
    except (OSError, ValueError, OverflowError, RecursionError) as exc:
        cli.error('输入无效 ' + str(exc))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        brief(report)
    if args.release:
        raise SystemExit({'推荐':0,'回退':1,'待查':2}[report['decision']])


if __name__ == '__main__':
    main()
