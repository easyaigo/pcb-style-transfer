#!/usr/bin/env python3
"""Inspect a local KiCad PCB without opening the project or loading third-party scripts."""
import argparse
from collections import Counter
import json
import re
import sys

from kicad_layout import load
from route_metrics import MM, Routes


def snapshot(board):
    """Adapt explicit KiCad tracks to the mil graph. The layer ids are internal."""
    inner = {row[1] for row in board['tracks'] if re.fullmatch(r'In[1-9]\d?\.Cu', row[1])}
    layers = {'F.Cu': 1, **{x: 20+int(x[2:-3]) for x in sorted(inner, key=lambda s: int(s[2:-3]))},
              'B.Cu': 2}
    layout, uncertain = {}, set()
    counts = Counter(p['ref'].casefold() for p in board['parts'])
    for p in board['parts']:
        ref = p['ref']
        if not ref or counts[ref.casefold()] != 1:
            uncertain.update(a['net'] for a in p['pads'] if a['net'])
            continue  # Never join unrelated pads via duplicate references.
        pins = []
        for pad in p['pads']:
            metal = pad['layer'] == '*.Cu' and pad['type'] == 'thru_hole'
            layer = 12 if metal else layers.get(pad['layer'])
            if pad['type'] == 'np_thru_hole':
                layer = None
            pins.append(dict(PadNumber=pad['no'], Net=pad['net'], X=pad['x']/MM, Y=pad['y']/MM,
                             Layer=layer, Metallization=metal))
        layout[ref] = dict(pins=pins, value=p['value'], footprint=p['footprint'],
                           AddIntoBom=not p.get('dnp'), Layer=layers[p['side']+'.Cu'])
    return dict(layout=layout, uncertain_nets=sorted(uncertain), format='kicad', unit='mil',
                copper_layers=list(layers.values()),
                lines=[[net, layers.get(layer), *(x/MM for x in values)]
                       for net, layer, *values in board['tracks']],
                vias=[[net, *(x/MM for x in values)] for net, *values in board['holes']])


def measure(board, pairs):
    routes = Routes(snapshot(board))
    return [dict(src=a, dst=b, **routes.path(a, b)) for a, b in pairs]


def summary(board):
    return dict(version=board['version'], footprints=len(board['parts']),
                pads=sum(len(p['pads']) for p in board['parts']), segments=board['segments'],
                vias=board['vias'], through=len(board['holes']), mask_graphics=board['mask_graphics'])


def main(argv=None):
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument('board')
    cmd.add_argument('--pair', nargs=2, action='append', default=[], metavar=('FROM', 'TO'))
    opt = cmd.parse_args(argv)
    try:
        board = load(opt.board)
        print(json.dumps(dict(**summary(board), warnings=board['warnings'],
                              pairs=measure(board, opt.pair) if opt.pair else [],
                              scope='焊盘中心和显式直线段，未建模铜区、圆弧及孔深。缺测不能判为断路。'),
                         ensure_ascii=False, indent=2))
    except (OSError, ValueError, ArithmeticError) as err:
        print('无法读取 PCB', err, file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
