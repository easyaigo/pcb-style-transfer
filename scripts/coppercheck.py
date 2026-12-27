#!/usr/bin/env python3
"""Offline, limited Gerber copper continuity check for JLCEDA Pro exports.

python3 coppercheck.py board.zip probes.json --out report.json
python3 coppercheck.py board.zip --board data/recheck.json --out report.json
The second form validates the four-layer TwinQuartz design against its
reopened layout and the exported flying-probe list (22 distinct DIP pins).
probes.json: {"GND_A": [[x1, y1], [x2, y2]], "GND_B": [...]}, coordinates
in Gerber mil. Use distinct plated through-hole centres, not SMD pads or
editor coordinates. Exit 0 = passed, 1 = anomaly, 2 = inconclusive.

Requires pycairo, numpy, opencv-python. Only the four specified copper
files and round through drills are analysed. Unsupported syntax is rejected.
The result covers supplied probes only, never a physical isolation rating.
"""
import argparse
import hashlib
import json
import math
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

MM = 1 / 0.0254  # all coordinates internally in mil
LAYERS = ('GTL', 'G1', 'G2', 'GBL')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def drills(source):
    """Strict subset of the decimal, absolute Excellon used by JLCEDA."""
    unit = plated = diameter = None
    tools, rows = {}, []
    absolute = False
    for raw in source.splitlines():
        line = raw.strip()
        if line.startswith(';TYPE='):
            need(line in (';TYPE=PLATED', ';TYPE=NON_PLATED'), line)
            plated = line == ';TYPE=PLATED'
        elif not line or line[0] == ';' or line in ('%', 'M48', 'G05'):
            continue
        elif line == 'M30':
            return rows
        elif line == 'G90':
            absolute = True
        elif re.fullmatch(r'(METRIC|INCH),[LT]Z(?:,0+\.0+)?', line):
            unit = MM if line.startswith('METRIC') else 1000
        elif re.fullmatch(r'T\d+C[\d.]+', line):
            tool, width = line.split('C')
            tools[tool] = unit * float(width)
        elif re.fullmatch(r'T\d+', line):
            diameter = tools[line]
        else:
            m = re.fullmatch(r'X(-?\d+\.\d+)Y(-?\d+\.\d+)', line)
            need(m and plated is not None and diameter and absolute,
                 'unsupported or incomplete drill data: ' + line[:64])
            x, y = (float(q) * unit for q in m.groups())
            rows.append((x, y, diameter / 2, plated))
    raise ValueError('missing drill end marker')


def copper(source):
    """Record dark Gerber artwork and the copper regions in mil."""
    surface = cairo.RecordingSurface(cairo.CONTENT_ALPHA, None)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_NONE)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    tools, regions = {}, 0
    region = multi = False
    unit = scale = pos = aperture = start = None
    for line in map(str.strip, source.splitlines()):
        if not line or line.startswith('G04') or line in ('%LPD*%', 'G90*'):
            continue
        if line == 'M02*':
            need(not region and scale and unit, 'incomplete layer')
            return surface, regions
        if line == 'G75*':
            multi = True
            continue
        if line in ('%MOMM*%', '%MOIN*%'):
            unit = MM if line == '%MOMM*%' else 1000
            continue
        m = re.fullmatch(r'%FSLAX(\d)(\d)Y\1\2\*%', line)
        if m:
            scale = 10 ** int(m[2])
            continue
        m = re.fullmatch(r'%ADD(\d+)([CRO]),([\d.]+)(?:X([\d.]+))?\*%', line)
        if m:
            need((m[2] == 'C') == (m[4] is None), 'unsupported aperture hole')
            tools[int(m[1])] = (m[2], float(m[3]) * unit, float(m[4] or m[3]) * unit)
            continue
        m = re.fullmatch(r'(?:G54)?D(\d+)\*', line)
        if m:
            aperture = tools[int(m[1])]
            continue
        if line == 'G36*':
            need(not region, 'nested region')
            region, start = True, None
            ctx.new_path()
            continue
        if line == 'G37*':
            need(region and start is not None and math.dist(pos, start) < 0.01,
                 'open polygon')
            ctx.close_path()
            ctx.fill()
            regions += 1
            region = False
            continue
        m = re.fullmatch(r'G0([123])X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([123])\*', line)
        need(m and scale and unit, 'unsupported Gerber command: ' + line[:64])
        mode, op = int(m[1]), int(m[6])
        x, y = (int(q) * unit / scale for q in (m[2], m[3]))
        if op == 2:
            if region:
                if start is not None:
                    need(math.dist(pos, start) < .01, 'open subpath')
                ctx.move_to(x, y)
                start = (x, y)
        elif op == 3:
            need(not region and aperture, 'undefined flash')
            shape, w, h = aperture
            if shape == 'R':
                ctx.rectangle(x-w/2, y-h/2, w, h)
                ctx.fill()
            elif w == h:
                ctx.arc(x, y, w/2, 0, math.tau)
                ctx.fill()
            else:
                dx, dy = max(0, w-h)/2, max(0, h-w)/2
                ctx.set_line_width(min(w, h))
                ctx.move_to(x-dx, y-dy)
                ctx.line_to(x+dx, y+dy)
                ctx.stroke()
        else:
            need(pos is not None and (not region or start is not None), 'missing start')
            if not region:
                need(aperture and aperture[0] == 'C', 'non-circular draw')
                ctx.set_line_width(aperture[1])
                ctx.move_to(*pos)
            if mode == 1:
                ctx.line_to(x, y)
            else:
                need(multi and m[4], 'non-multiquadrant arc')
                cx, cy = (p + int(q) * unit / scale for p, q in zip(pos, (m[4], m[5])))
                radius = math.dist(pos, (cx, cy))
                need(abs(math.hypot(x-cx, y-cy)-radius) < .05, 'ambiguous arc')
                a, b = math.atan2(pos[1]-cy, pos[0]-cx), math.atan2(y-cy, x-cx)
                if pos == (x, y):
                    b = a + (math.tau if mode == 3 else -math.tau)
                (ctx.arc if mode == 3 else ctx.arc_negative)(cx, cy, radius, a, b)
            if not region:
                ctx.stroke()
        pos = (x, y)
    raise ValueError('missing Gerber end marker')


def load(path):
    layers, holes, regions = {}, set(), {}
    with zipfile.ZipFile(path) as arc:
        for item in arc.infolist():
            ext = Path(item.filename).suffix[1:].upper()
            if ext in LAYERS or ext == 'DRL':
                need(item.file_size < 32_000_000, 'oversize input')
                raw = arc.read(item).decode('utf-8-sig')
                if ext == 'DRL':
                    holes.update(drills(raw))
                else:
                    need(ext not in layers, 'duplicate layer')
                    layers[ext], regions[ext] = copper(raw)
            elif re.fullmatch(r'G\d+|G[PT]\d+|GBR|XLN|TXTDRILL', ext):
                raise ValueError('unexpected copper or drill file ' + ext)
    need(set(layers) == set(LAYERS), 'expected GTL, G1, G2 and GBL')
    need(any(h[3] for h in holes), 'no plated holes')
    return layers, sorted(holes), regions


def locate(probes, holes):
    need(isinstance(probes, dict) and len(probes) >= 2, 'need two or more named domains')
    index = {}
    for name, points in probes.items():
        need(name.strip() and isinstance(points, list), 'invalid probe set')
        ids = set()
        for p in points:
            need(isinstance(p, list) and len(p) == 2 and all(math.isfinite(x) for x in p),
                 'invalid probe location')
            hits = [i for i, h in enumerate(holes) if h[3] and math.dist(h[:2], p) < .1]
            need(len(hits) == 1, f'{name} {p}: no unique plated drill within 0.1 mil')
            ids.add(hits[0])
        need(len(ids) >= 2, name + ': need two distinct plated holes')
        index[name] = ids
    return index


def board_probes(path, board_path, holes):
    """Match by pin ID first. Allow one translation, no mirroring or scaling."""
    board = json.loads(board_path.read_text(encoding='utf-8-sig'))
    sizes = {f'{net}_{channel}': count for channel in 'AB'
             for net, count in [('IN', 4), ('OUT', 4), ('GND', 3)]}
    grounds = ('GND_A', 'GND_B')
    stack = [1, 15, 16, 2]
    need(board['stack'] == stack and sorted(board['layers']) == sorted(stack),
         'unexpected copper stack')
    need(sorted((n, l) for n, l, _ in board['pours']) ==
         sorted((n, l) for n in grounds for l in stack) and board['filled'] == 8,
         'expected two filled ground regions on each layer')
    need({n: len(ids) for n, ids in board['nets'].items()} == sizes, 'unexpected net counts')
    members, pin_map = defaultdict(list), {}
    for ref, component in board['layout'].items():
        for pin, net, x, y in component['pins']:
            key = f'{ref}_{pin}'
            need(key not in pin_map and net in sizes, 'bad reopened pin ' + key)
            pin_map[key] = (net, x, y)
            members[net].append(f'{ref}.{pin}')
    for n, pins in board['nets'].items():
        need(sorted(pins) == sorted(members[n]), 'layout/net mismatch: ' + n)
    with zipfile.ZipFile(path) as arc:
        files = [f for f in arc.infolist() if Path(f.filename).name == 'FlyingProbeTesting.json']
        need(len(files)==1 and files[0].file_size < 4_000_000, 'missing or oversized probe list')
        fp = json.loads(arc.read(files[0]))
    need(fp['lengthUnit']=='mil', 'unknown flying probe units')
    flying = {}
    for row in fp['pins']['rows']:
        d = dict(zip(fp['pins']['fields'], row))
        key = d['PIN_NAME']
        need(d['PIN_TYPE']=='DIP' and d['HOLE_SIZE'] == d['HOLE_LEN'] > 0,
             'expected a round through-hole: ' + key)
        record = (d['NET_NAME'], d['PIN_X'], d['PIN_Y'], d['HOLE_SIZE'])
        need(flying.setdefault(key, record)==record, 'conflicting probe records: ' + key)
    need(set(flying)==set(pin_map) and len(flying)==22, 'expected 22 matching pin IDs')
    need(sum(h[3] for h in holes)==22, 'expected 22 plated through holes')
    shift = None
    probes, matched = defaultdict(list), []
    for key, (net, x, y) in sorted(pin_map.items()):
        name, px, py, diameter = flying[key]
        need(net==name, 'exported net differs at ' + key)
        offset = [px-x, py-y]
        if shift is None:
            shift = offset
        need(math.dist(offset, shift) < .01, 'inconsistent coordinate offsets at ' + key)
        hits = [(hx, hy, 2*r) for hx, hy, r, plated in holes
                if plated and math.hypot(px-hx, py-hy) < .1]
        need(len(hits)==1 and abs(hits[0][2]-diameter)<.1, 'drill mismatch at ' + key)
        probes[net].append([px, py])
        matched.append(dict(pin=key, net=net, xy_mil=[px, py], drill_mil=diameter))
    need(len({tuple(p) for pts in probes.values() for p in pts})==22,
         'multiple pins at the same probe')
    return probes, dict(stack=stack, layer_count=len(stack), probe_count=len(flying),
                        net_count=len(sizes), flying_rows=len(fp['pins']['rows']),
                        offset_mil=shift, pins=matched,
                        gerber_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                        board_sha256=hashlib.sha256(board_path.read_bytes()).hexdigest())


def analyse(layers, holes, index, density):
    # Copper is rasterised in its real unit system. Drill cuts are subtracted
    # before labelling. Only metal meeting a plated wall may link two layers.
    extents = [s.ink_extents() for s in layers.values() if s.ink_extents()[2] > 0]
    x0, y0 = (min(e[i] for e in extents)-10 for i in (0, 1))
    width, height = (math.ceil((max(e[i]+e[i+2] for e in extents)-origin+10)*density)
                     for i, origin in enumerate((x0, y0)))
    need(width*height <= 100_000_000 and max(width, height) < 30000, 'board exceeds raster budget')
    rings = []
    for x, y, r, plated in holes:
        cx, cy, rr = (x-x0)*density, (y-y0)*density, r*density
        need(2 <= rr < 500 and min(cx, width-cx, cy, height-cy) >= rr+2, 'drill out of range')
        ys, xs = np.ogrid[int(cy-rr-2):int(cy+rr+3), int(cx-rr-2):int(cx+rr+3)]
        d = np.hypot(xs+.5-cx, ys+.5-cy)
        rings.append(((slice(int(cy-rr-2), int(cy+rr+3)), slice(int(cx-rr-2), int(cx+rr+3))),
                      d < rr, (d >= rr) & (d < rr+1.15), plated))
    parent = {}
    def root(n):
        parent.setdefault(n, n)
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n
    required = set.union(*index.values())
    areas, layer_groups = {}, defaultdict(dict)
    for layer in LAYERS:
        frame = cairo.ImageSurface(cairo.FORMAT_A8, width, height)
        ctx = cairo.Context(frame)
        ctx.scale(density, density)
        ctx.translate(-x0, -y0)
        ctx.set_source_surface(layers[layer], 0, 0)
        ctx.paint()
        frame.flush()
        ink = np.ndarray((height, width), dtype=np.uint8, buffer=frame.get_data(),
                         strides=(frame.get_stride(), 1))
        for sl, drill, wall, plated in rings:
            ink[sl][drill] = 0
        _, labels, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
        contacts = defaultdict(set)
        for i, (sl, _, wall, plated) in enumerate(rings):
            if not plated:
                continue
            neighbours = np.unique(labels[sl][wall])
            if i in required and layer in ('GTL','GBL'):
                need(0 not in neighbours, f'probe lacks full annulus at {holes[i][:2]} on {layer}')
            for label in neighbours:
                if label:
                    contacts[i].add(int(label))
                    key = layer, int(label)
                    parent[root(key)] = root(i)
                    areas[key] = int(stats[label, cv2.CC_STAT_AREA])
        for name, ids in index.items():
            layer_groups[name][layer] = (len(set.union(*(contacts[i] for i in ids)))
                                         if all(contacts[i] for i in ids) else None)
        del labels, ink, frame, ctx
    groups = {net: {root(i) for i in pins} for net, pins in index.items()}
    out = {}
    for n, ids in groups.items():
        area = {l: sum(count for key, count in areas.items() if key[0]==l and root(key) in ids)
                for l in LAYERS}
        out[n] = dict(probes=len(index[n]), copper_groups=len(ids),
                      direct_groups_by_layer=layer_groups[n],
                      other_net_names=sorted(m for m, gs in groups.items() if m != n and gs & ids),
                      connected_area_mm2={l: round(a / (density*MM)**2, 3) for l,a in area.items()})
    return out


def check(path, probes=None, board_path=None):
    global np, cv2, cairo
    import numpy as np
    import cv2
    import cairo
    cv2.setNumThreads(1)
    layers, holes, regions = load(path)
    meta = {}
    if board_path is not None:
        probes, meta = board_probes(Path(path), Path(board_path), holes)
    index = locate(probes, holes)
    if board_path is not None:
        need(len(set.union(*index.values()))==22, 'duplicate plated hole assignments')
    a, b = (analyse(layers, holes, index, d) for d in (1, 2))
    def signature(analysis):
        return [(n, e['copper_groups'], e['other_net_names'], e['direct_groups_by_layer'])
                for n,e in analysis.items()]
    need(signature(a)==signature(b), 'connectivity differs between 1000 and 2000 dpi')
    passed = all(e['copper_groups']==1 and not e['other_net_names'] for e in b.values())
    scope = '四层铜图与圆形通孔的双分辨率检查，仅覆盖传入的探针。'
    if board_path is not None:
        scope = 'TwinQuartz 六网 22 个直插引脚，核对重开快照、飞针、钻孔与四层铜图。'
        meta['ground_groups_ok'] = all(
            all(g == 1 for g in b[n]['direct_groups_by_layer'].values())
            for n in ('GND_A','GND_B')) and all(v >= 2 for v in regions.values())
        passed = passed and meta['ground_groups_ok']
    return {**meta, 'pass':passed, 'status':'pass' if passed else 'anomaly', 'dpi':[1000,2000],
            'plated_holes':sum(h[3] for h in holes), 'regions':regions, 'nets':b,
            'scope':scope+'未核查板外裁切、实物导通、绝缘耐压或高频性能。'}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('gerber')
    ap.add_argument('probes', nargs='?', type=Path)
    ap.add_argument('--board', type=Path, help='TwinQuartz native recheck.json')
    ap.add_argument('--out', type=Path, required=True)
    args = ap.parse_args()
    try:
        need(bool(args.probes) != bool(args.board), 'provide probes.json or --board recheck.json')
        probes = json.loads(args.probes.read_text(encoding='utf-8-sig')) if args.probes else None
        result = check(args.gerber, probes, args.board)
        code = 0 if result['pass'] else 1
    except Exception as exc:
        result = {'pass':False, 'status':'unverified', 'reason':str(exc)[:300]}
        code = 2
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='pins'}, ensure_ascii=False))
    return code


if __name__ == '__main__':
    sys.exit(main())
