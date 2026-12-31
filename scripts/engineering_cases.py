#!/usr/bin/env python3
"""离线查询同一对引脚的多版测量。仅比较局部几何，不能据此推荐整板。"""
import argparse
from decimal import Decimal
import json
import math
from pathlib import Path
import re


DEFAULT = Path(__file__).resolve().parents[1] / 'examples' / 'engineering' / 'measurements.json'
METRICS = ('direct_mm', 'path_mm', 'vias')
TRENDS = {'improved': '局部改善', 'regressed': '局部回退', 'conflict': '指标冲突',
          'missing': '缺测待查', 'unchanged': '指标不变'}
LIMIT = ('差值为后版减前版。改善与回退只描述本对引脚的直距、显式路径和过孔数增减。'
         '路径已计两端补偿，补偿按起点、终点列出。缺测不按零计，未做实物验证，不推荐整板。')
REF = r'[A-Za-z][A-Za-z0-9_-]*'
PIN = REF + r'\.[A-Za-z0-9_+-]+'
IDENT = r'[A-Za-z0-9][A-Za-z0-9_.-]*'


def _object(items):
    row = {}
    for k, v in items:
        if k in row:
            raise ValueError('重复 JSON 字段 ' + k)
        row[k] = v
    return row


def _number(token):
    x = float(token)
    if not math.isfinite(x) or (x == 0 and Decimal(token) != 0):
        raise ValueError('数值溢出或非有限数')
    return x


def _fields(row, required, where, optional=()):
    if type(row) is not dict:
        raise ValueError(where + ' 应为对象')
    missing = set(required) - row.keys()
    extra = row.keys() - set(required) - set(optional)
    if missing or extra:
        raise ValueError('%s 缺少 %s，多出 %s' % (where, sorted(missing), sorted(extra)))


def _text(value, where, pattern=None):
    if (type(value) is not str or not value.strip() or not value.isprintable()
            or (pattern and not re.fullmatch(pattern, value))):
        raise ValueError(where + ' 文本为空或格式有误')
    return value


def _list(value, where, minimum=1):
    if type(value) is not list or len(value) < minimum:
        raise ValueError('%s 至少需要 %d 项' % (where, minimum))
    return value


def _sample(row, where):
    _fields(row, METRICS, where, ('ends_mm', 'ends_mil', 'reason', 'method'))
    keys = {'ends_mm', 'ends_mil'}.intersection(row)
    if len(keys) != 1:
        raise ValueError(where + ' 两端补偿须且仅须给出 ends_mm 或 ends_mil')
    unit = keys.pop()
    ends = row[unit]
    if type(ends) is not list or len(ends) != 2:
        raise ValueError(where + ' 需要按起终点顺序给出两个补偿量')
    for key in ('method', 'reason'):
        if key in row:
            _text(row[key], where + '.' + key)
    direct, path, vias = (row[k] for k in METRICS)
    for value in (direct, path, *ends):
        if value is not None and (type(value) not in (int, float) or
                                  not math.isfinite(value) or value < 0):
            raise ValueError(where + ' 长度须为非负有限数或 null')
    if vias is not None and (type(vias) is not int or vias < 0 or path is None):
        raise ValueError(where + ' vias 须为非负整数，未量到路径时须为 null')
    incomplete = None in (direct, path, vias, *ends)
    if incomplete != ('reason' in row):
        raise ValueError(where + ' 缺测时必须说明 reason，测量完整时请移除 reason')
    if path is not None:
        scale = Decimal('0.0254') if unit == 'ends_mil' else Decimal(1)
        added = sum(Decimal(str(x)) * scale for x in ends if x is not None)
        # 直距、路径和两个补偿量分别保留五位毫米时可能有独立舍入误差。
        upper = Decimal(str(path)) + Decimal('0.00002')
        if (direct is not None and upper < Decimal(str(direct))) or upper < added:
            raise ValueError(where + ' 含补偿路径短于直距或已知补偿量之和')


def validate(data):
    """检查全数据集，包括查询选择范围之外的记录。"""
    _fields(data, ('schema', 'bench_verified', 'versions', 'cases'), '根节点')
    if type(data['schema']) is not int or data['schema'] != 1 or data['bench_verified'] is not False:
        raise ValueError('仅接受 schema=1 且 bench_verified=false 的几何记录')
    versions = []
    for version in _list(data['versions'], 'versions', 2):
        _fields(version, ('id', 'label', 'source'), '版本', ('evidence_id',))
        key = _text(version['id'], '版本 id', IDENT)
        if key in versions:
            raise ValueError('版本 id 重复 ' + key)
        versions.append(key)
        for name in version.keys() - {'id'}:
            _text(version[name], key + '.' + name)
    ids = set()
    for case in _list(data['cases'], 'cases'):
        _fields(case, ('id', 'topic', 'refs', 'tradeoff', 'risk', 'verify', 'pairs'), '案例')
        name = _text(case['id'], '案例 id', IDENT)
        if name in ids:
            raise ValueError('案例 id 重复 ' + name)
        ids.add(name)
        for field in ('topic', 'tradeoff', 'risk', 'verify'):
            _text(case[field], name + '.' + field)
        refs = [_text(r, name + '.refs', REF).upper() for r in _list(case['refs'], name + '.refs')]
        if len(set(refs)) != len(refs):
            raise ValueError(name + ' 位号重复')
        pairs = set()
        for pair in _list(case['pairs'], name + '.pairs'):
            _fields(pair, ('src', 'dst', 'samples'), name)
            pins = [_text(pair[k], name + '.' + k, PIN).upper() for k in ('src', 'dst')]
            where = name + ' ' + '→'.join(pins)
            key = frozenset(pins)
            if len(key) < 2 or key in pairs:
                raise ValueError(where + ' 端点相同或引脚对重复')
            pairs.add(key)
            if any(p.split('.')[0] not in refs for p in pins):
                raise ValueError(where + ' 端点位号未列入 refs')
            _fields(pair['samples'], versions, where)
            for version in versions:
                _sample(pair['samples'][version], where + ' ' + version)
    return data


def load(path=DEFAULT):
    return validate(json.loads(Path(path).read_text(encoding='utf-8-sig'),
                               object_pairs_hook=_object, parse_float=_number,
                               parse_constant=_number))


def compare(a, b):
    """首末差值独立计算，补偿量仅作测量依据，不作为改善指标。"""
    delta = {}
    for key in METRICS:
        if a[key] is None or b[key] is None:
            delta[key] = None
        elif key == 'vias':
            delta[key] = b[key] - a[key]
        else:
            delta[key] = float(Decimal(str(b[key])) - Decimal(str(a[key])))
    known = [x for x in delta.values() if x is not None]
    up, down = any(x > 0 for x in known), any(x < 0 for x in known)
    missing = 'reason' in a or 'reason' in b
    if up and down:
        trend = 'conflict'
    elif missing:
        trend = 'missing'
    elif up:
        trend = 'regressed'
    elif down:
        trend = 'improved'
    else:
        trend = 'unchanged'
    return dict(delta=delta, trend=trend, missing=missing)


def query(data, ref=None, topic=None, before=None, after=None, trend=None):
    """按案例位号、领域和引脚对变化取交集。输入需先经 load 或 validate。"""
    ids = [v['id'] for v in data['versions']]
    before = ids[0] if before is None else before
    after = ids[-1] if after is None else after
    if before not in ids or after not in ids or ids.index(before) >= ids.index(after):
        raise ValueError('请按先后顺序选择两个版本，可用 ' + ', '.join(ids))
    matches = []
    for case in data['cases']:
        if topic and topic.casefold() not in case['topic'].casefold():
            continue
        if ref and ref.upper() not in (r.upper() for r in case['refs']):
            continue
        rows = []
        for pair in case['pairs']:
            samples = pair['samples']
            result = compare(samples[before], samples[after])
            if trend and trend != result['trend'] and not (trend == 'missing' and result['missing']):
                continue
            rows.append(dict(pair, **result))
        if rows:
            matches.append(dict(case, pairs=rows))
    return dict(bench_verified=False, scope=LIMIT, versions=data['versions'],
                before=before, after=after, cases=matches)


def _show(n, signed=False):
    if n is None:
        return '待查'
    return ('+' if signed and n > 0 else '') + str(n)


def display(report):
    print('引脚对照  %s → %s' % (report['before'], report['after']))
    print(report['scope'])
    for v in report['versions']:
        print(v['id'], v['label'], '·', v['source'], v.get('evidence_id', '')[:12])
    if not report['cases']:
        print('没有符合条件的引脚对。')
    for case in report['cases']:
        print('\n%s  %s  %s' % (case['topic'], case['id'], '、'.join(case['refs'])))
        for pair in case['pairs']:
            print(' ', pair['src'], '→', pair['dst'], TRENDS[pair['trend']])
            for v in report['versions']:
                sample = pair['samples'][v['id']]
                unit = 'mm' if 'ends_mm' in sample else 'mil'
                ends = '、'.join(_show(x) for x in sample['ends_' + unit])
                print('   ', v['id'], '直距', _show(sample['direct_mm']), 'mm',
                      '路径', _show(sample['path_mm']), 'mm', '过孔', _show(sample['vias']),
                      '两端补偿', ends, unit, sample.get('method', ''), sample.get('reason', ''))
            diff = [_show(pair['delta'][k], True) for k in METRICS]
            print('    变化  直距 %s mm  路径 %s mm  过孔 %s' % tuple(diff))
        print('  取舍', case['tradeoff'])
        print('  风险', case['risk'])
        print('  验证', case['verify'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path, nargs='?', default=DEFAULT, help='默认读随附 measurements.json')
    parser.add_argument('--ref', help='案例包含的完整位号，如 U90，保留该案例的相关支路')
    parser.add_argument('--topic', help='领域关键词')
    parser.add_argument('--before', help='前版 id，默认最早')
    parser.add_argument('--after', help='后版 id，默认最后')
    parser.add_argument('--trend', choices=TRENDS, help='，'.join(k + ' ' + v for k, v in TRENDS.items()))
    parser.add_argument('--json', action='store_true', help='输出 JSON')
    parser.add_argument('--check', action='store_true', help='仅校验全部记录')
    args = parser.parse_args(argv)
    if args.check and any((args.ref, args.topic, args.before, args.after, args.trend)):
        parser.error('--check 不能与查询条件同时使用')
    try:
        data = load(args.file)
        if args.check:
            info = dict(valid=True, bench_verified=False, versions=len(data['versions']),
                        cases=len(data['cases']), pairs=sum(len(c['pairs']) for c in data['cases']))
            print(json.dumps(info) if args.json else
                  '数据校验通过，{versions} 版，{cases} 个案例，{pairs} 对引脚。未验证实物。'.format(**info))
            return 0
        report = query(data, args.ref, args.topic, args.before, args.after, args.trend)
    except (OSError, ValueError, RecursionError, OverflowError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    else:
        display(report)
    return 0 if report['cases'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
