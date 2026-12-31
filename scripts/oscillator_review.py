#!/usr/bin/env python3
"""Look for a supported MCU, passive crystal and one load capacitor on the same net."""
import argparse
import json
from math import hypot
from pathlib import Path
import re
import sys

import decision_notes
from open_layout import load, snapshot
from pin_review import Board, ST, describe
from placement_delta import signature
from route_metrics import MM, Routes
from validation import read_json

RP = 'https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf#page=590'


def ref(alias):
    return alias.rsplit('.', 1)[0]


def starting_pins(b):
    for u, part in sorted(b.parts.items()):
        if part.get('AddIntoBom') is not True:
            continue
        if (part.get('ManufacturerId'), part.get('SupplierId')) == ('STM32F407ZGT6TR', 'C1340481'):
            for pin in ('23', '24', '8', '9'):
                yield u+'.'+pin, ST, '高速' if pin in ('23', '24') else '低速'
        elif (part.get('value', '').strip().upper() == 'RP2040' and
              'QFN' in part.get('footprint', '').upper()):
            for pin in ('20', '21'):
                yield u+'.'+pin, RP, 'XIN' if pin == '20' else 'XOUT'


def return_evidence(b, alias):
    """Only measure one same-layer approach to a uniquely nearest through via."""
    pad = b.pad[alias]
    layer, net = pad['Layer'], b.net(alias)
    out = dict(pin=alias, net=net, direct_mm=None, path_mm=None, added_mm=None,
               status='no_unique_via', plane_checked=False)
    if layer not in b.routes.layers:
        return dict(out, status='unknown_layer')
    candidates = sorted((hypot(x-pad['X'], y-pad['Y']), x, y, diam)
                        for n, x, y, drill, diam, *span in b.d['vias'] if n == net and not span)
    if not candidates or (len(candidates) > 1 and candidates[1][0] - candidates[0][0] < 1e-6):
        return out
    dist, x, y, diam = candidates[0]
    out.update(direct_mm=round(dist*MM, 5), status='no_explicit_path')
    lines = [l for l in b.d['lines'] if l[0] == net and l[1] == layer]
    if not any((x, y) in (tuple(l[2:4]), tuple(l[4:6])) for l in lines):
        return out
    target = dict(PadNumber=1, X=x, Y=y, Layer=layer, Net=net, Pad=['ELLIPSE', diam, diam])
    d = dict(copper_layers=[layer], vias=[], lines=lines,
             layout={ref(alias): {'pins': [pad]}, '@via': {'pins': [target]}})
    row = Routes(d).path(alias, '@via.1', grid=b.grid)
    if row.get('terminals') and row['terminals']['@via.1']['gap_mil'] != 0:
        return out
    if row['status'] == 'ok':
        out.update(path_mm=row['path_mm'], added_mm=row.get('added_mm', 0.0), status='ok')
    return out


def analyze(b):
    rows, skipped = [], []
    for u, source, name in starting_pins(b):
        net = b.net(u)
        if not net:
            continue

        def skip(reason):
            skipped.append(dict(pin=u, net=net, reason=reason))

        group = b.by_net[net]
        crystals, caps = b.targets(u, '(?:X|Y)'), b.targets(u, 'C')
        if net in b.ambiguous or net in b.d.get('uncertain_nets', ()) or len(group) != 3 or len(crystals) != 1 or len(caps) != 1:
            skip('出现电阻支路，不能跨网拼接' if b.targets(u, 'R') else '未唯一识别同网三端')
            continue
        x, c = crystals[0], caps[0]
        crystal, cap = b.parts[ref(x)], b.parts[ref(c)]
        if any(b.pad[k].get('Layer') not in (*b.routes.layers, 12) for k in (u, x, c)):
            skip('铜层证据不全')
            continue
        if (len(crystal['pins']) not in (2, 4) or len(cap['pins']) != 2 or
                (source == RP and 'crystal' not in crystal.get('footprint', '').lower())):
            skip('请人工核对无源晶体和负载器件')
            continue
        others = [ref(c)+'.'+str(p['PadNumber']) for p in cap['pins']
                  if str(p['PadNumber']) != c.rsplit('.', 1)[1]]
        if len(others) != 1 or not re.fullmatch(r'(?:.*/)?(?:GND|VSS|AGND|DGND)\d*', b.net(others[0]) or '', re.I):
            skip('负载另一端地网未确认')
            continue
        ground = others[0]
        if any(p.get('Net') and p['Net'] != b.net(ground) and
               re.fullmatch(r'(?:.*/)?(?:GND|VSS|AGND|DGND)\d*', p['Net'], re.I)
               for p in crystal['pins']):
            skip('晶体外壳和负载参考网不一致')
            continue
        if not any(p.get('Net') == b.net(ground) for p in b.parts[ref(u)]['pins']):
            skip('芯片未见相同地网')
            continue
        measures = [b.measure(left, right) for left, right in ((u, x), (u, c), (x, c))]
        rows.append(dict(mcu=u, crystal=x, capacitor=c, net=net, kind=name, source=source,
                         ground=return_evidence(b, ground),
                         signal_layers=sorted({l[1] for l in b.d['lines'] if l[0] == net and type(l[1]) is int}),
                         net_vias=sum(v[0] == net for v in b.d['vias']),
                         measurements=measures, complete=all(m['status'] == 'ok' for m in measures)))
    return dict(rows=rows, skipped=skipped, winner=None, bench_verified=False)


def evidence(row):
    g = row['ground']
    ret = g['pin']+' 接 '+g['net']
    if g['direct_mm'] is not None:
        ret += '，到最近同网贯通孔直距 %.3f mm' % g['direct_mm']
    if g['path_mm'] is not None:
        ret += '，本层显式走线 %.3f mm' % g['path_mm']
        if g['added_mm']:
            ret += '（含端点补偿 %.3f mm）' % g['added_mm']
    else:
        ret += '，同层到孔路径待核'
    ret += '。尚未验证参考面连续性，不能当作真实回流距离。'
    vias = '、'.join('待查' if m['vias'] is None else str(m['vias']) for m in row['measurements'])
    change = '三条显式路径换层用孔依次为 '+vias+'。'
    paths = '。'.join(describe(m) for m in row['measurements'])+'。'
    return ret, change, paths


def cards(result):
    return [dict(scope='crystal', branch=row, level='晶体支路', title=row['mcu']+' · '+row['kind']+'与 '+row['capacitor'],
                 proof=''.join(evidence(row)), measurements=row['measurements'],
                 pins=[row[k] for k in ('mcu','crystal','capacitor')]+[row['ground']['pin']],
                 trap='只缩短一段，漏看另一支绕行。显式折线也可能与铺铜并联。',
                 action='对照制造输出检查地铜、换层和相邻网络。三条路径可能共用铜段，不能相加评分。换料要重新核对负载和起振。',
                 reference=row['source']) for row in result['rows']]


def read_board(path, grid):
    if path.suffix == '.kicad_pcb':
        if grid:
            raise ValueError('KiCad 板不启用 4 mil 网格补偿')
        board = load(path)
        return Board(snapshot(board)), board['warnings']
    d = read_json(path)
    signature(d)
    return Board(d, grid=grid), []


def compare(a, b):
    if a.d.get('format') != b.d.get('format') or signature(a.d) != signature(b.d):
        raise ValueError('引脚、网络、实装或叠层不一致，不能作同板对照')
    for refname, part in a.parts.items():
        if any(part.get(k) != b.parts[refname].get(k) for k in ('ManufacturerId','value','footprint')):
            raise ValueError('器件或封装已变化，需重新确认角色')
    left, right = analyze(a), analyze(b)
    def key(row):
        return row['mcu'], row['crystal'], row['capacitor'], row['ground']['pin']
    index = {key(row): row for row in left['rows']}
    if not index or index.keys() != {key(row) for row in right['rows']}:
        raise ValueError('没有一一对应的晶体支路')
    changes = []
    for row in right['rows']:
        prior = index[key(row)]
        diff = []
        for ma, mb in zip(prior['measurements'], row['measurements']):
            value = None
            if ma['status'] == mb['status'] == 'ok':
                value = round(mb['path_mm'] - ma['path_mm'], 5)
            bound = sum(m.get('added_mm') or 0 for m in (ma, mb)) + .00002
            diff.append(dict(src=ma['src'], dst=ma['dst'], delta_mm=value,
                             below_correction=value is not None and abs(value) <= bound))
        changes.append(dict(mcu=row['mcu'], pairs=diff))
    return dict(before=left, after=right, changes=changes, winner=None)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('board', type=Path)
    cli.add_argument('--after', type=Path)
    cli.add_argument('--grid-4mil', action='store_true')
    cli.add_argument('--json', action='store_true')
    cli.add_argument('--decisions', type=Path)
    args = cli.parse_args(argv)
    try:
        a, warnings = read_board(args.board, args.grid_4mil)
        if args.after:
            b, more = read_board(args.after, args.grid_4mil)
            warnings.extend(more)
            report = compare(a, b)
            sections = [('前版', report['before']), ('后版', report['after'])]
        else:
            report = analyze(a)
            sections = [('本板', report)]
        notes = decision_notes.active(args.decisions)
        for _, part in sections:
            if 'crystal' in notes:
                part['personal'] = [{k: card[k] for k in ('title','personal','priority_checks','action') if k in card}
                                    for card in decision_notes.apply(cards(part), notes)]
        if args.json:
            print(json.dumps(dict(report, warnings=warnings), ensure_ascii=False, indent=2))
            return 0
        for warning in sorted(set(warnings)):
            print('解析提醒', warning)
        for title, part in sections:
            print(title, '命中 %d 条同网三端支路' % len(part['rows']))
            for card in decision_notes.apply(cards(part), notes):
                if 'personal' in card:
                    print(card['action'])
                print(card['title'], card['proof'])
            for row in part['skipped']:
                print(row['pin'], row['reason'])
        print('无自动选版。未匹配不表示没有问题，换层用孔不含孔深和通孔焊盘。')
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError) as exc:
        print('复核失败', exc, file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
