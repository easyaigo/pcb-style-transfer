#!/usr/bin/env python3
"""Search first-person PCB lessons offline, including optional private notes."""
import argparse
import json
import math
import re
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / 'examples' / 'field' / 'cases.json'
STAGES = ('布局', '布线', '铺铜', '复查')


def read_json(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('重复字段 ' + key)
            result[key] = value
        return result

    def finite(text):
        x = float(text)
        if not math.isfinite(x):
            raise ValueError('不接受非有限数字')
        return x
    return json.loads(Path(path).read_text(encoding='utf-8-sig'),
                      object_pairs_hook=pairs, parse_float=finite, parse_constant=finite)


def catalog(extra=None):
    cases = []
    ids = set()
    for path in [BOOK] + ([extra] if extra is not None else []):
        data = read_json(path)
        if type(data) is not list or not data:
            raise ValueError('案例集必须为非空数组')
        for row in data:
            keys = {'id','source','stage','tags','title','origin','author','observed','check','limit'}
            if type(row) is not dict or set(row) != keys:
                raise ValueError('案例字段缺失或拼错')
            if any(type(row[k]) is not str or not row[k].strip() for k in keys - {'tags'}):
                raise ValueError('空字段或类型错误')
            ref = row['id']
            if not re.fullmatch('[a-z][a-z0-9_-]*', ref) or ref in ids:
                raise ValueError('案例编号无效或重复 ' + ref)
            ids.add(ref)
            tags = row['tags']
            if (type(tags) is not list or not tags or any(type(t) is not str or not t.strip() for t in tags)
                    or len(set(tags)) != len(tags)):
                raise ValueError('检查标签 ' + ref)
            if row['stage'] not in STAGES or row['source'] not in ('个人','公开','示例'):
                raise ValueError('阶段或来源类别无效 ' + ref)
            if row['source'] == '公开':
                u = urlparse(row['origin'])
                if u.scheme != 'https' or not u.hostname or u.username is not None:
                    raise ValueError('公开案例需作者原文 https 地址 ' + ref)
            cases.append(row)
    return cases


def search(rows, terms=(), stage=None, source=None):
    result = []
    for row in rows:
        if (stage and row['stage'] != stage) or (source and row['source'] != source):
            continue
        words = [row[k] for k in ('id','title','author','observed','check','limit')] + row['tags']
        if all(any(t.casefold() in w.casefold() for w in words) for t in terms):
            result.append(row)
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('terms', nargs='*', help='多个词取交集，例如 接口 插拔')
    cli.add_argument('--stage', choices=STAGES)
    cli.add_argument('--source', choices=['个人','公开','示例'])
    cli.add_argument('--extra', type=Path, help='附加本机 JSON 数组，不写回')
    cli.add_argument('--json', action='store_true')
    args = cli.parse_args()
    try:
        matches = search(catalog(args.extra), args.terms, args.stage, args.source)
    except (ValueError, OSError, RecursionError) as exc:
        cli.error(str(exc))
    if args.json:
        print(json.dumps(matches, ensure_ascii=False, indent=2))
    else:
        for m in matches:
            print('[{id}] {stage} / {source} · {title}\n  记录  {observed}\n  复核  {check}\n  边界  {limit}\n  依据  {author} · {origin}\n'.format(**m))
        print('共 %d 例' % len(matches) if matches else '未命中，不能推断风险已消除')
    return 0 if matches else 1


if __name__ == '__main__':
    raise SystemExit(main())
