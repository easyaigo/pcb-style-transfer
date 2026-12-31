#!/usr/bin/env python3
"""Compile measurements from completed local inspect_board runs. Never upload anything."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from engineering_cases import validate
import oscillator_review
from pin_review import Board, pin_cards, signal_review
from floating_review import floating_review
from placement_delta import signature
from validation import read_json


def evidence(folder):
    root = Path(folder)
    receipt = read_json(root / 'integrity.json')
    before = receipt.get('before')
    if (receipt.get('complete') is not True or receipt.get('unchanged') is not True or
            not before or before != receipt.get('after') or not before.get('sha256')):
        raise ValueError('原件检查未完成或前后不一致')
    raw = root / 'board.json'
    d = read_json(raw)
    if d.get('schema') != 1 or d.get('unit') != 'mil':
        raise ValueError('需要 inspect_board 生成的 mil 快照')
    if d.get('passed') is not True or d.get('issues') != [] or d.get('ratlines') != 0:
        raise ValueError('PCB 原生检查未通过，不能进入已布通的经验库')
    recorded = receipt.get('evidence')
    if not recorded or any(recorded.get(name) != sha256((root / name).read_bytes()).hexdigest()
                           for name in ('board.json', 'review.json')):
        raise ValueError('板快照或报告与本次采集记录不一致，旧版目录请重新读取')
    report = read_json(root / 'review.json')
    return d, report.get('grid_4mil') is True, sha256(raw.read_bytes()).hexdigest()


def sample(b, src, dst):
    row = b.measure(src, dst)
    if not row.get('net'):
        raise ValueError('端点不唯一或网络不符 ' + src + ' / ' + dst)
    s = {k: row[k] for k in ('direct_mm', 'path_mm', 'vias')}
    s['method'] = row.get('mode', 'original_graph' if row['status'] == 'ok' else row['status'])
    if row['status'] != 'ok':
        s.update(reason='未定位完整的同网显式路径，需核对铜面与原生检查。', ends_mil=[None, None])
    elif row.get('terminals'):
        s['ends_mil'] = [row['terminals'][x]['gap_mil'] for x in (src, dst)]
    else:
        s['ends_mil'] = [0, 0]
    return s


def compile_data(records):
    if len(records) < 2:
        raise ValueError('至少提供两个运行目录')
    versions, boards = [], {}
    expected = signature(records[0][0])
    hashes = set()
    for n, (d, grid, digest) in enumerate(records, 1):
        if signature(d) != expected:
            raise ValueError('叠层、位号、实装状态、采购编号或引脚网络不同')
        if digest in hashes:
            raise ValueError('重复快照不能充当独立改版')
        hashes.add(digest)
        k = 'v%d' % n
        boards[k] = Board(d, grid=grid)
        checked = d.get('erc', [])
        erc = ('未查 ERC' if not checked else 'ERC 有提示' if
               any(p.get('ok') is not True or p.get('issues') for p in checked) else 'ERC 通过')
        versions.append(dict(id=k, label='第 %d 版' % n, evidence_id=digest,
                             source='本地 PCB 复查完成，' + erc))
    cases, seen = [], set()

    def group(title, rows, trade, risk, verify):
        pairs = []
        for m in rows:
            a, z = m['src'], m['dst']
            key = tuple(sorted((a, z)))
            if key in seen:
                continue
            seen.add(key)
            pairs.append(dict(src=a, dst=z, samples={k: sample(b, a, z) for k, b in boards.items()}))
        if pairs:
            refs = sorted({p[k].rsplit('.', 1)[0] for p in pairs for k in ('src', 'dst')})
            cases.append(dict(id='group%d' % (len(cases)+1), topic=title, refs=refs, pairs=pairs,
                              tradeoff=trade, risk=risk, verify=verify))

    base = boards['v1']
    for card in oscillator_review.cards(oscillator_review.analyze(base)) + pin_cards(base):
        group(card['title'], card['measurements'], card['action'],
              card.get('risk', card['trap']), '回看两版同一组焊盘和邻近参考铜。' + card['trap'])
    channels, _ = floating_review(base)
    for row in channels:
        segments = [m for branch in row['branches'] for m in branch['segments']]
        group('第 %d 路栅极' % row['number'], segments,
              '按两组串阻分别比较去程，返回路径单列。',
              '不能把单条短线当成完整回路。', '复核两只开关器件各自的源极与栅极波形。')
    for row in signal_review(base)['pairs']:
        group('两端网络', [row], '先比较路径与直距，再查换层是否增加。',
              '一对引脚变短可能挤占其他线路。', '查相邻走线、回流与制造文件。')
    if not cases:
        raise ValueError('没有可复测的端点对，未写入空经验库')
    return validate(dict(schema=1, versions=versions, cases=cases, bench_verified=False))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs', nargs='+', type=Path, help='按先后顺序列出复查目录')
    parser.add_argument('--out', type=Path, required=True, help='仓库外尚不存在的私有 JSON')
    args = parser.parse_args(argv)
    try:
        if Path(__file__).resolve().parents[1] in args.out.resolve().parents:
            raise ValueError('请选择 Skill 目录外的私有位置')
        data = compile_data([evidence(folder) for folder in args.runs])
        with args.out.open('x', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write('\n')
        print('写入 %d 版、%d 组，保留本地。请逐项复核，未验证实物。' %
              (len(data['versions']), len(data['cases'])))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print('无法汇编经验库', exc, file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
