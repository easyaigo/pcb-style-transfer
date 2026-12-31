#!/usr/bin/env python3
"""Turn a measured trade-off into a question. Record a decision only after explicit feedback."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from branch_tradeoff import detect
from casebook import read_json
from engineering_cases import load

ROOT = Path(__file__).resolve().parents[1]
SCOPES = ('crystal', 'feedback', 'vcap', 'switch', 'esd', 'floating')
TEXT = ('when', 'decision', 'why', 'exception')
QUESTION = '你会先检查什么，哪项不能牺牲？什么情况要换做法？也可以只确认检查顺序。'


def propose(scope, context, history=None, before=None, after=None, pin=None):
    if scope not in SCOPES or not context.strip():
        raise ValueError('请注明触发场景和当时的取舍')
    data = dict(schema=1, state='draft', scope=scope, context=context, question=QUESTION,
                evidence=[], limits='几何变化只用于提问，无法推断个人意图或实物性能。')
    if history:
        if not before or not after or before == after:
            raise ValueError('请选择同一组数据的不同前后版')
        db = load(history)
        found = detect(db, before, after)
        versions = {v['id']: v for v in db['versions']}
        data['history'] = dict(sha256=sha256(Path(history).read_bytes()).hexdigest(),
                               versions=[versions[k] for k in (before, after)])
        data['evidence'] = [x for x in found['changes'] if not pin or x['pin'] == pin]
        groups = {c['id']: c for c in db['cases']}
        for e in data['evidence']:
            ends = (set(e['shorter']['pair']) | set(e['longer']['pair'])) - {e['pin']}
            peers = [p for p in groups[e['case']]['pairs'] if {p['src'], p['dst']} == ends]
            if len(peers) == 1:
                p = peers[0]
                e['other_arm'] = dict(pair=[p['src'], p['dst']],
                                      before_mm=p['samples'][before]['path_mm'],
                                      after_mm=p['samples'][after]['path_mm'])
        if not data['evidence']:
            raise ValueError('未发现相反变化，不编造取舍。可只按口述场景起草')
        if len(data['evidence']) > 12:
            raise ValueError('请用 --pin 选择要复盘的共用引脚')
    elif before or after or pin:
        raise ValueError('缺少历史文件')
    return data


def checked_text(s):
    if type(s) is not str or not s.strip() or len(s) > 500 or not s.isprintable():
        raise ValueError('请提供 1–500 字单行纯文本')
    return s.strip()


def validate(note):
    if (type(note) is not dict or note.get('schema') != 1 or note.get('scope') not in SCOPES
            or note.get('state') not in ('draft','confirmed')):
        raise ValueError('判断记录格式或状态不明')
    checked_text(note.get('context'))
    if note['state'] == 'confirmed':
        if note.get('policy') not in ('remind','return_first') or (
                note['policy'] == 'return_first' and note['scope'] != 'crystal'):
            raise ValueError('该检查顺序仅适用晶体三端')
        for field in TEXT:
            checked_text(note.get(field))
    return note


def confirm(draft, when, decision, exception, why=None, return_first=False):
    if validate(draft)['state'] != 'draft':
        raise ValueError('请基于新草稿记录新的选择')
    return validate(dict(draft, state='confirmed', when=when, decision=decision,
                         why=why if why is not None else '未说明，不能从成板反推。',
                         exception=exception, policy='return_first' if return_first else 'remind'))


def save(path, data):
    validate(data)
    if Path(path).is_symlink():
        raise ValueError('输出不能是符号链接')
    path = Path(path).resolve()
    if ROOT in path.parents or path == ROOT or path.suffix != '.json':
        raise ValueError('请选择仓库外新的私有 JSON 文件')
    payload = json.dumps(data, ensure_ascii=False, indent=2)+'\n'
    if len(payload.encode()) > 128000:
        raise ValueError('请缩小复盘范围')
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'w',
                   encoding='utf-8') as stream:
        stream.write(payload)


def read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 128000:
        raise ValueError('需要小于 128 KB 的普通判断记录')
    return validate(read_json(path))


def active(folder=None):
    folder = Path(folder or os.environ.get('PCB_DECISIONS') or ROOT/'local'/'decisions')
    if not folder.exists():
        if os.environ.get('PCB_DECISIONS') or folder != ROOT/'local'/'decisions':
            raise ValueError('指定的判断目录不存在')
        return {}
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError('请指定本机独立判断目录')
    items = {}
    for path in sorted(folder.glob('*.json')):
        note = read(path)
        if note['state'] != 'confirmed':
            continue
        key = note['scope']
        if key in items:
            raise ValueError('同一主题存在多份启用记录，请先确认本次适用版本 '+key)
        items[key] = {k: note[k] for k in (*TEXT, 'policy')}
    return items


def apply(cards, notes):
    """Use typed roles assigned by reviewers. Never execute any text or expose historical measurements."""
    for card in cards:
        key = card.get('scope')
        if key not in notes:
            continue
        n = notes[key]
        card['personal'] = dict(n)
        prompt = '适用条件　'+n['when']+'。个人判断　'+n['decision']+'。'
        if n['why'] != '未说明，不能从成板反推。':
            prompt += '理由　'+n['why']+'。'
        prompt += '适用边界　'+n['exception']+'。'
        if n['policy'] == 'return_first':
            prompt = '个人复查顺序　先查回流与换层，再并排复核三条路径。'
            prompt += '适用条件　'+n['when']+'。适用边界　'+n['exception']+'。'
            row = card['branch']
            pending = ['参考地铜连续性需另查制造输出']
            if row['ground']['path_mm'] is None:
                pending.append('接地端到孔的显式线缺测')
            if not row['complete']:
                pending.append('有信号支路缺测')
            if any(m['vias'] for m in row['measurements']):
                pending.append('有换层，先查邻近回流通道')
            card['priority_checks'] = pending
            prompt += '本次先查　'+'，'.join(pending)+'。保留三段对照，暂不选版。'
        card['action'] = prompt+' '+card['action']
    return cards


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='operation', required=True)
    draft = sub.add_parser('draft')
    draft.add_argument('--scope', required=True, choices=SCOPES)
    draft.add_argument('--context', required=True)
    draft.add_argument('--history', type=Path)
    for key in ['before','after','pin']:
        draft.add_argument('--'+key)
    accept = sub.add_parser('confirm', help='只在本人明确说明判断后使用')
    accept.add_argument('draft', type=Path)
    accept.add_argument('--when', required=True)
    accept.add_argument('--decision', required=True)
    accept.add_argument('--why')
    accept.add_argument('--exception', required=True)
    accept.add_argument('--return-first', action='store_true')
    for p in (draft, accept):
        p.add_argument('--out', type=Path, required=True)
    show = sub.add_parser('show')
    show.add_argument('--folder', type=Path)
    a = parser.parse_args(argv)
    try:
        if a.operation == 'show':
            print(json.dumps(active(a.folder), ensure_ascii=False, indent=2))
            return 0
        if a.operation == 'draft':
            row = propose(a.scope, a.context, a.history, a.before, a.after, a.pin)
            for e in row['evidence']:
                print(e['topic'], e['pin'], '小差异，先复测' if e['below_correction'] else '')
                for arm in ('shorter','longer'):
                    r = e[arm]
                    print(' → '.join(r['pair']), '%.3f → %.3f mm' % (r['before_mm'], r['after_mm']))
                other = e.get('other_arm')
                if other:
                    print('另两端', ' → '.join(other['pair']), other['before_mm'], '→', other['after_mm'], 'mm')
            print(row['question'])
        else:
            row = confirm(read(a.draft), a.when, a.decision, a.exception, a.why, a.return_first)
        save(a.out, row)
        print('已保存', row['state'], a.out)
    except (OSError, TypeError, KeyError, ValueError) as err:
        print('记录失败', err, file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
