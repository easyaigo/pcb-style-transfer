#!/usr/bin/env python3
"""Find measured pairs sharing a pin that moved in opposite directions."""
import argparse
from collections import defaultdict
from itertools import combinations
import json
import sys

from engineering_cases import DEFAULT, load, query


def correction(sample):
    if 'ends_mil' in sample:
        unit, arms = .0254, sample['ends_mil']
    else:
        unit, arms = 1, sample['ends_mm']
    if None in arms:
        return None
    return sum(arms) * unit


def detect(data, before=None, after=None, ref=None):
    report = query(data, ref=ref, before=before, after=after)
    before, after = report['before'], report['after']
    changes, unavailable, count = [], 0, 0
    for case in report['cases']:
        by_pin = defaultdict(list)
        for p in case['pairs']:
            a, b = (p['samples'][k] for k in (before, after))
            delta = p['delta']['path_mm']
            ca, cb = correction(a), correction(b)
            if None in (delta, ca, cb):
                unavailable += 1
                continue
            count += 1
            if delta == 0:
                continue
            record = dict(pair=[p['src'], p['dst']], before_mm=a['path_mm'],
                          after_mm=b['path_mm'], delta_mm=delta,
                          via_delta=p['delta']['vias'], small=abs(delta) <= ca+cb+.00002)
            by_pin[p['src']].append(record)
            by_pin[p['dst']].append(record)
        for pin, arms in sorted(by_pin.items()):
            for arm, other in combinations(arms, 2):
                short, long = sorted((arm, other), key=lambda r: r['delta_mm'])
                if short['delta_mm'] < 0 < long['delta_mm']:
                    changes.append(dict(case=case['id'], topic=case['topic'], pin=pin,
                                        shorter=short, longer=long, verify=case['verify'],
                                        below_correction=short['small'] or long['small']))
    return dict(before=before, after=after, comparable=count, unresolved=unavailable,
                changes=changes, bench_verified=False)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('file', nargs='?', default=DEFAULT)
    p.add_argument('--before')
    p.add_argument('--after')
    p.add_argument('--ref')
    p.add_argument('--json', action='store_true')
    a = p.parse_args(argv)
    try:
        result = detect(load(a.file), a.before, a.after, a.ref)
    except (ValueError, OSError, TypeError, ArithmeticError) as exc:
        print('无法核对', exc, file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    print('%s → %s　可比 %d 对，缺测 %d 对，同脚反向变化 %d 组' %
          (result['before'], result['after'], result['comparable'], result['unresolved'], len(result['changes'])))
    for item in result['changes']:
        print(item['topic'], item['pin'], '· 小差值需复测' if item['below_correction'] else '')
        for key in ('shorter', 'longer'):
            row = item[key]
            print('  %s　%.3f → %.3f mm（%+.3f）' %
                  (' → '.join(row['pair']), row['before_mm'], row['after_mm'], row['delta_mm']))
        print(' ', item['verify'])
    print('路径可共享铜线。方向相反仅提示重新检查，不能相加推断线长、因果或实物表现。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
