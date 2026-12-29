"""Compare an independently specified terminal map against each operating mode."""
import argparse
import json
import re
from pathlib import Path

from casebook import read_json

CODES = {'通过':0, '回退':1, '待查':2}


def label(text):
    return type(text) is str and text.strip() == text and text and text.isprintable()


def endpoint(text):
    # Explicit NC is different from a net whose name is literally NC.
    return label(text) and (text == 'NC' or
            (text.startswith(('net:', 'rail:')) and label(text.split(':', 1)[1])))


def assess(data):
    missing, blocked, checked = [], [], []
    if type(data) is not dict:
        data = {}
    if set(data) - {'pins','expected','observed'}:
        missing.append('有未识别字段')
    pins = data.get('pins')
    if type(pins) is not list or not pins or any(not label(p) or
            not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*\.[A-Za-z0-9_-]+', p) for p in pins):
        missing.append('需要完整的物理脚清单，如 U1.6')
        pins = []
    if len(set(pins)) != len(pins):
        missing.append('物理脚重复')
    expected, observed = data.get('expected'), data.get('observed')
    if type(expected) is not dict or not expected:
        expected = {}
        missing.append('缺少按模式列出的独立依据')
    if type(observed) is not dict:
        observed = {}
        missing.append('缺少实读接法')
    for extra in observed.keys() - expected.keys():
        missing.append(f'{extra} 没有对应设计要求')
    for mode, wanted in expected.items():
        actual = observed.get(mode)
        if not label(mode) or type(wanted) is not dict or not wanted:
            missing.append(f'{mode} 模式要求不完整')
            continue
        if type(actual) is not dict:
            missing.append(f'{mode} 未读取该模式')
            actual = {}
        for pin in sorted((actual.keys() | wanted.keys()) - set(pins)):
            missing.append(f'{mode} {pin} 未列入独立脚清单')
        for pin in pins:
            a, b = wanted.get(pin), actual.get(pin)
            tag = f'{mode} {pin}'
            if not endpoint(a) or not endpoint(b):
                missing.append(tag + ' 需要明确目标及连接记录，不能用空值代替 NC')
            elif a != 'NC' and b != 'NC' and a.split(':',1)[0] != b.split(':',1)[0]:
                missing.append(tag + ' 需要统一直接网络或解析后的供电端口径')
            else:
                checked.append(dict(mode=mode, pin=pin, expected=a, observed=b))
                if a != b:
                    blocked.append(f'{tag} 应为 {a}，实读 {b}')
    return dict(decision='回退' if blocked else '待查' if missing else '通过',
                blocked=blocked, missing=missing, checked=checked, bench_verified=False)


def main():
    parser = argparse.ArgumentParser(description='逐模式比对物理引脚、供电端和明确空脚')
    parser.add_argument('file')
    parser.add_argument('--json',action='store_true')
    args = parser.parse_args()
    try:
        result = assess(read_json(args.file))
    except (OSError, ValueError, RecursionError) as exc:
        result = dict(decision='待查', missing=[str(exc)], blocked=[],checked=[],bench_verified=False)
    sample = Path(__file__).resolve().parents[1] / 'examples/field/modes.json'
    result['input_kind'] = '合成示例' if Path(args.file).resolve() == sample else '输入摘要'
    if args.json:
        print(json.dumps(result,ensure_ascii=False,indent=2))
    else:
        print(result['input_kind'])
        for c in result['checked']:
            print('{mode}  {pin}  {expected} → {observed}'.format(**c))
        for reason in result['blocked']+result['missing']:
            print('  '+reason)
        print(result['decision'],'· 仅比对输入摘要，未测电压或波形')
    return CODES[result['decision']]


if __name__ == '__main__':
    raise SystemExit(main())
