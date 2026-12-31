#!/usr/bin/env python3
"""Find and reproduce measurements on version-pinned public boards, offline by default."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import quote

from cc_observation import observe
from open_layout import load, measure, summary, snapshot
from oscillator_review import analyze
from pin_review import Board

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'examples/public_boards'


def records():
    return json.loads((DATA/'index.json').read_text(encoding='utf-8'))


def extract(board, spec):
    result = dict(counts=summary(board), cc=observe(board), warnings=board['warnings'])
    result['oscillator'] = analyze(Board(snapshot(board)))
    if spec.get('pairs'):
        result['pairs'] = measure(board, spec['pairs'])
    for ref, pad_ids in spec.get('inspect', {}).items():
        candidates = [p for p in board['parts'] if p['ref'] == ref]
        if len(candidates) != 1:
            raise ValueError('目标位号缺失或重复 ' + ref)
        part, = candidates
        data = {k: part[k] for k in ('side', 'value', 'angle', 'footprint', 'x', 'y')}
        # Keep all pads sharing a number. Shield tabs frequently have duplicate IDs.
        data['pads'] = sorted([p['no'], p['net'], p['size'], p['x'], p['y']]
                              for p in part['pads'] if p['no'] in pad_ids)
        if set(p[0] for p in data['pads']) != set(pad_ids):
            raise ValueError('缺少目标焊盘 ' + ref)
        result.setdefault('parts', {})[ref] = data
    return result


def source(item, raw=False):
    repo, commit, path = item['repo'], item['commit'], item['path']
    if (not re.fullmatch(r'[\w.-]+/[\w.-]+', repo) or not re.fullmatch('[a-f0-9]{40}', commit)
            or not path.endswith('.kicad_pcb') or path.startswith('/') or '..' in path.split('/')):
        raise ValueError('无效的公开源')
    prefix = ('https://raw.githubusercontent.com/' + repo if raw else
              'https://github.com/' + repo + '/blob')
    return prefix + '/' + commit + '/' + quote(path)


def checked(data, item):
    if len(data) != item['bytes'] or sha256(data).hexdigest() != item['sha256']:
        raise ValueError('原文件与记录的大小或 SHA-256 不符')
    return data


def verify(folder, name, item, download=False):
    if not re.fullmatch('[a-z0-9-]+', name) or not 0 < item['bytes'] <= 16000000:
        raise ValueError('样本名或大小无效')
    path = folder/(name+'.kicad_pcb')
    if download and not path.exists():
        from urllib.request import build_opener, HTTPRedirectHandler

        class LocalOnly(HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):
                return None

        with build_opener(LocalOnly).open(source(item, True), timeout=30) as stream:
            data = checked(stream.read(item['bytes']+1), item)
        with path.open('xb') as handle:
            handle.write(data)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != item['bytes']:
        raise ValueError('缺少原件或文件大小不符')
    checked(path.read_bytes(), item)
    if extract(load(path), item['spec']) != item['observed']:
        raise ValueError('复测与冻结读数不同，请查版本和量法')


def lookup(index, query):
    return [c for c in index['cases'] if query.casefold() in
            (json.dumps(c, ensure_ascii=False) + ' ' + index['boards'][c['files'][0]]['repo']).casefold()]


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('query', nargs='?', default='')
    action = cli.add_mutually_exclusive_group()
    action.add_argument('--verify', type=Path, help='只读校验缓存目录')
    action.add_argument('--fetch', type=Path, help='明确允许匿名取回原件、校验后写到仓库外缓存')
    action.add_argument('--cc', type=Path, help='按网络复核另一块本地 .kicad_pcb 文件')
    cli.add_argument('--json', action='store_true')
    args = cli.parse_args(argv)
    try:
        if args.cc:
            b = load(args.cc)
            print(json.dumps(dict(connectors=observe(b), warnings=b['warnings'],
                                  scope='只读网络声明，未判定铜连接、实装、协议及端口角色。'),
                             ensure_ascii=False, indent=2))
            return 0
        index = records()
        cases = lookup(index, args.query)
        if not cases:
            raise ValueError('没有匹配的经验')
        subset = {n: index['boards'][n] for case in cases for n in case['files']}
        folder = args.fetch or args.verify
        if args.fetch:
            dest = folder.resolve()
            if ROOT == dest or ROOT in dest.parents:
                raise ValueError('缓存需放在仓库外')
            folder = dest
            folder.mkdir(parents=True, exist_ok=True)
        if folder:
            for name, item in subset.items():
                try:
                    verify(folder, name, item, bool(args.fetch))
                except (OSError, ValueError) as err:
                    raise ValueError(name + ' ' + str(err)) from err
            print('哈希和几何复测均匹配 %d 份 PCB' % len(subset), file=sys.stderr)
        if args.json:
            print(json.dumps(dict(cases=cases, boards=subset), ensure_ascii=False, indent=2))
        else:
            for case in cases:
                print('\n' + case['title'] + ' · ' + case['kind'] + ' · ' + case['license'])
                for label, field in [('作者记录', 'account'), ('板上复测', 'fact'),
                                     ('下一块板', 'action'), ('适用边界', 'limit')]:
                    print('  ' + label + '　' + case[field])
                print('  ' + case['evidence'])
                for name in case['files']:
                    print('  ' + name + '　' + source(subset[name]))
    except (OSError, ValueError) as err:
        print('公开板复核失败', err, file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
