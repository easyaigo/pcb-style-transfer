"""A read-only, one-variable experiment using the existing assembly fixture."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
import re

import trial

ROOT = Path(__file__).resolve().parents[1]
REVIEWS = ('access', 'population', 'modes')


def parse_height(text):
    if text == 'unknown':
        return None
    if not re.fullmatch(r'[3-6](?:[.][0-9]{1,2})?', text) or Decimal(text) > 6:
        raise argparse.ArgumentTypeError('支架下表面高度请输入 3 至 6 mm，最多两位小数，未知填 unknown')
    return Decimal(text)


def experiment(height, style=True):
    board = trial.read(ROOT / 'examples/05_assembly.json')
    profile = trial.read(trial.DEFAULT)
    rules = board['review_plan']['access']
    pick = next(c for c in board['candidates'] if c['id'] == 'B')
    access = pick['reviews']['access']
    bracket = next(o for o in access['obstacles'] if o['id'] == 'BRACKET')
    # Only the underside changes. Keep the upper surface and every other field.
    bracket['box'][2] = None if height is None else float(height)
    top = Decimal(str(access['moving'][5]))
    clearance = Decimal(str(rules['clearance']))
    report = trial.run(board, profile, enabled=style, release=True, required=REVIEWS)
    row = next(c for c in report['candidates'] if c['id'] == 'B')
    check = next(x for x in row['reviews']['access']['checks'] if x['id'] == 'BRACKET')
    return dict(height_mm=None if height is None else float(height),
                plug_top_mm=float(top), clearance_mm=float(clearance),
                gap_mm=None if height is None else float(height - top),
                raise_by_mm=None if height is None else float(max(0, top + clearance - height)),
                contact_mm=check['contact_mm'], reason=check['result'],
                b_status=row['decision'], selected=report['selected'],
                evidence=report)


def describe(result):
    height, gap = result['height_mm'], result['gap_mm']
    if height is None:
        what = '高度未知 → 需要测量支架底面，不能假设插头能拔出'
    else:
        why = (f'重叠 {-gap:.2f} mm' if gap < 0 else
               '刚好接触' if gap == 0 else f'净距 {gap:.2f} mm')
        span = result['contact_mm']
        if span:
            why += f'（拔出 {span[0]:g} 至 {span[1]:g} mm）'
        delta = result['raise_by_mm']
        remedy = f'还需抬高底面 {delta:.2f} mm' if delta else '已满足样例余量'
        what = f'底面 {height:.2f} mm → {why}，{remedy}'
    return f"{what}。B {result['b_status']}，推荐 {result['selected'] or '待定'}"


def main():
    parser = argparse.ArgumentParser(description='模拟选板。仅调整 B 的支架下表面，不修改文件或启动 EDA。')
    parser.add_argument('--height', type=parse_height, default=argparse.SUPPRESS,
                        help='底面 Z 坐标，单位 mm，3 至 6 或 unknown。省略时同时试算四种情况')
    parser.add_argument('--no-style', action='store_true', help='在可选项中用总线长排序')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    heights = [args.height] if hasattr(args, 'height') else list(map(parse_height, ['3','4.49','4.50','unknown']))
    rows = [experiment(h, not args.no_style) for h in heights]
    if args.json:
        print(json.dumps(dict(simulation=True, bench_verified=False, trials=rows),
                         ensure_ascii=False, indent=2))
        return
    print('模拟选板 · 两版飞线都为零，B 少两个过孔，但插头拔得出来吗？')
    print(f"P1 顶面 {rows[0]['plug_top_mm']:.2f} mm，本例要求至少 {rows[0]['clearance_mm']:.2f} mm 净距。")
    for row in rows:
        print(describe(row))
    print('合格候选按总线长排序。' if args.no_style else '先查装配和接线，再按个人偏好选板。')
    print('仅为样例包络试算。未修改 PCB，未计实物公差，换板请按结构图复核。')


if __name__ == '__main__':
    main()
