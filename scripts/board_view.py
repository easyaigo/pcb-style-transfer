"""将 mil 快照中的指定焊盘和孔位画成独立 SVG，供离线 HTML 报告使用。

图中高亮的是窗口内的同网直线段，包含分支，不推断铺铜、最短路径或导通。
Y 向上，中心位置与标尺等比。为便于阅读，线宽、标记和虚框均为示意。
"""
from collections import defaultdict
from html import escape
import math
import unicodedata


INK = '#183649'
MUTED = '#47677b'
COLORS = ('#00746b', '#a64a15', '#3654ba', '#973f79', '#587329', '#b23647')
DASH = ('2 6', '10 5 2 5', '12 5 2 5 2 5', '6 4 2 4 2 4')
MM = .0254
WIDTH, LEFT, RIGHT = 760, 148, 612


def _clean(s):
    # All board text is plain XML text, never a tag, URL, CSS, or identifier.
    return ''.join(ch if unicodedata.category(ch)[0] != 'C' else ' ' for ch in str(s))


def _short(s, cells=11):
    s = _clean(s)
    width = 0
    for i, c in enumerate(s):
        width += 2 if unicodedata.east_asian_width(c) in ('W', 'F') else 1
        if width > cells:
            return s[:max(1, i-1)] + '…'
    return s


def _num(n):
    if type(n) not in (int, float) or not math.isfinite(n):
        raise ValueError("坐标和图形尺寸必须是有限数值")
    return n


def _xy(item):
    return _num(item['X']), _num(item['Y'])


def _net(item):
    name = item.get('Net')
    return name if isinstance(name, str) and name.strip() else ''


def _size(pad):
    shape = pad.get('Pad') or []
    hole = pad.get('Hole') or []
    diameter = _num(hole[1]) if len(hole) > 1 and hole[0] == 'ROUND' else 0
    w, h = (_num(shape[1]), _num(shape[2])) if len(shape) > 2 else (0, 0)
    return max(w, 0), max(h, 0), max(diameter, 0)


def _text(x, y, s, size=16, color=INK, weight=500, anchor='start'):
    return (f'<text x="{x:.1f}" y="{y:.1f}" fill="{color}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(_clean(s))}</text>')


def _positions(ys, height):
    """Labels stay in separate gutters, in the same order as their pads."""
    result = []
    for y in ys:
        result.append(max(y, result[-1]+62 if result else 32))
    limit = height-32
    for i in reversed(range(len(result))):
        result[i] = min(result[i], limit)
        limit = result[i]-62
    return result


def _bounds(part):
    box = part.get('bbox') or part
    if not all(k in box for k in ('minX', 'minY', 'maxX', 'maxY')):
        return None
    x, y, u, v = (_num(box[k]) for k in ('minX', 'minY', 'maxX', 'maxY'))
    return (x, y, u, v) if u > x and v > y else None


def diagram(d, pins, hole=None, strip=None):
    """Return SVG text. pins contains 'ref.PadNumber' strings, hole is an optional pad.

    Unknown or duplicate aliases are rejected rather than labelled by guesswork.
    No script, stylesheet, ID, or external asset is needed, even for multiple plots.
    """
    lookup = defaultdict(list)
    for ref, part in d['layout'].items():
        for p in part['pins']:
            lookup[str(ref)+'.'+str(p['PadNumber'])].append((ref, p))
    marks, nets, refs = [], {}, set()
    for alias in dict.fromkeys(pins):
        if len(lookup[alias]) != 1:
            raise ValueError('引脚缺失或不唯一：' + _clean(alias))
        ref, p = lookup[alias][0]
        refs.add(ref)
        net = _net(p)
        if net:
            nets.setdefault(net, COLORS[len(nets) % len(COLORS)])
        marks.append((alias, net or '未分配', p, nets.get(net, MUTED)))
    if hole is not None:
        diameter = _size(hole)[2]
        desc = f'Ø {diameter*MM:.2f} mm' if diameter else '尺寸待核'
        marks.append(('孔位', desc, hole, '#a55406'))
    if not marks:
        raise ValueError('请指定引脚或孔位')
    box = _bounds(d['layout'][next(iter(refs))]) if len(refs) == 1 else None

    # Derive the window from requested features, not far-away power-net branches.
    xs, ys = [], []
    for _, _, p, _ in marks:
        x, y = _xy(p)
        radius = max(8, max(_size(p)) / 2)
        xs.extend((x-radius, x+radius))
        ys.extend((y-radius, y+radius))
    if box:
        xs.extend((box[0], box[2]))
        ys.extend((box[1], box[3]))
    # Preserve nearby detours of compact signal nets. Never zoom out to an
    # entire power plane just because one of its pads is in the selection.
    span = max(max(xs)-min(xs), max(ys)-min(ys), 100)
    for net in nets:
        local = [row for row in d['lines'] if row[0] == net]
        px = xs + [_num(t) for row in local for t in row[2:5:2]]
        py = ys + [_num(t) for row in local for t in row[3:6:2]]
        if max(max(px)-min(px), max(py)-min(py)) <= 1.8*span:
            xs, ys = px, py
    dx, dy = max(xs)-min(xs), max(ys)-min(ys)
    cx, cy = (max(xs)+min(xs))/2, (max(ys)+min(ys))/2
    height = max(320, min(480, int(420*dy/dx)), 62*((len(marks)+1)//2)+8)
    scale = min((RIGHT-LEFT-46)/max(dx, 100), (height-48)/max(dy, 80))
    def xy(x, y):
        return WIDTH/2 + (_num(x)-cx)*scale, height/2 - (_num(y)-cy)*scale

    def inside(x, y, r=0):
        return LEFT-r <= x <= RIGHT+r and -r <= y <= height+r

    def circle(x, y, r, fill, stroke, weight=1.5):
        return (f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{fill}" '
                f'stroke="{stroke}" stroke-width="{weight}"/>')

    layers = d.get('copper_layers') or [1, 15, 16, 2]
    traces = defaultdict(list)
    used = set()
    cropped = False
    for net, layer, ax, ay, bx, by, _width in d['lines']:
        if type(layer) is not int:
            raise ValueError('铜层编号必须为整数')
        x, y = xy(ax, ay)
        u, v = xy(bx, by)
        if net in nets and not (inside(x, y) and inside(u, v)):
            cropped = True
        if min(x, u) > RIGHT or max(x, u) < LEFT or min(y, v) > height or max(y, v) < 0:
            continue
        active = net in nets
        if active:
            used.add(layer)
        traces[(net if active else '', layer)].append(f'M{x:.2f} {y:.2f}L{u:.2f} {v:.2f}')
    order = list(dict.fromkeys([k for k in layers if k in used] + sorted(used)))
    inner = [k for k in order if k not in (1, 2)]
    def dash(k):
        return 'none' if k == 1 else '8 6' if k == 2 else DASH[inner.index(k) % len(DASH)]

    header = 50 + 29*((max(1, len(order))-1)//4)
    total = height + header + 48
    title = '局部走线与孔位 · ' + '、'.join(_clean(m[0]) for m in marks)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {total}" width="100%" '
        f'style="display:block;height:auto;max-width:100%" role="img" aria-label="{escape(title)}" '
        'font-family="Noto Sans CJK SC, Microsoft YaHei, sans-serif">',
        f'<title>{escape(title)}</title>',
        '<desc>Y 轴向上。颜色对应标注的网络，含同网分支。仅绘制局部直线段，线宽和标记仅作示意。</desc>',
        f'<rect width="{WIDTH}" height="{total}" rx="18" fill="#f2f7fa"/>',
        _text(18, 32, '局部走线', 21, INK, 700),
        circle(137, 25, 6, 'white', MUTED, 3), _text(150, 31, '过孔', 17, MUTED),
    ]
    for i, k in enumerate(order):
        x, y = 228 + 133*(i % 4), 25 + 29*(i//4)
        name = '顶层' if k == 1 else '底层' if k == 2 else f'层 {k}'
        out += [f'<path d="M{x} {y}h42" stroke="{INK}" stroke-width="4" stroke-dasharray="{dash(k)}"/>',
                _text(x+50, y+6, name, 17)]
    # A nested viewport clips geometry without shared clipPath IDs.
    out += [f'<g transform="translate(0 {header})">',
            f'<svg x="{LEFT}" y="0" width="{RIGHT-LEFT}" height="{height}" '
            f'viewBox="{LEFT} 0 {RIGHT-LEFT} {height}" overflow="hidden">',
            f'<rect x="{LEFT}" y="0" width="{RIGHT-LEFT}" height="{height}" fill="#fff"/>']
    # Both graticule axes use the labelled scale interval.
    max_mm = 106*MM/scale
    unit = 10**math.floor(math.log10(max_mm))
    step = max(n*unit for n in (1, 2, 5) if n*unit <= max_mm)
    gap = step*scale/MM
    grid = ''.join(f'M{LEFT+t*gap:.2f} 0v{height}' for t in range(1, math.ceil((RIGHT-LEFT)/gap)))
    grid += ''.join(f'M{LEFT} {t*gap:.2f}h{RIGHT-LEFT}' for t in range(1, math.ceil(height/gap)))
    out.append(f'<path d="{grid}" stroke="#e6eff3" fill="none"/>')

    pads = d.get('pads') or [p for entries in lookup.values() for _, p in entries]
    for p in pads:
        x, y = xy(*_xy(p))
        w, h, drill = (v*scale for v in _size(p))
        if not inside(x, y, max(w, h, drill)) or p is hole:
            continue
        accent = nets.get(_net(p))
        if w and h:
            kind = p['Pad'][0]
            rotation = -_num(p.get('Rotation', 0))
            out.append(f'<g transform="translate({x:.2f} {y:.2f}) rotate({rotation:.2f})" '
                       f'fill="{accent or "#dce7ed"}" fill-opacity="{.23 if accent else .85}" '
                       f'stroke="{accent or "#c2d2dc"}" stroke-width="1.2">')
            if kind == 'ELLIPSE':
                out.append(f'<ellipse rx="{w/2:.2f}" ry="{h/2:.2f}"/>')
            elif kind in ('OVAL', 'RECT'):
                r = min(w, h)/2 if kind == 'OVAL' else 0
                out.append(f'<rect x="{-w/2:.2f}" y="{-h/2:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{r:.2f}"/>')
            out.append('</g>')
        if drill:
            out.append(circle(x, y, drill/2, 'white', '#94aebf'))
    for (net, k), paths in sorted(traces.items(), key=lambda e: (bool(e[0][0]), e[0][1] != 1)):
        if net:
            out.append(f'<path d="{"".join(paths)}" fill="none" stroke="{nets[net]}" '
                       f'stroke-width="5" stroke-dasharray="{dash(k)}" stroke-linecap="{"round" if k == 1 else "butt"}"/>')
        else:
            out.append(f'<path d="{"".join(paths)}" fill="none" stroke="#c4d5df" stroke-width="1.6"/>')
    for net, vx, vy, *_ in d['vias']:
        x, y = xy(vx, vy)
        if inside(x, y, 7):
            out.append(circle(x, y, 6 if net in nets else 3, 'white',
                              nets.get(net, '#b4c8d4'), 3 if net in nets else 1.4))
    if box:
        x, y = xy(box[0], box[3])
        out.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{(box[2]-box[0])*scale:.2f}" '
                   f'height="{(box[3]-box[1])*scale:.2f}" fill="none" stroke="{MUTED}" '
                   'stroke-width="2" stroke-dasharray="7 7"/>')
    if strip:
        a, b = strip
        ux, uy = b[0]-a[0], b[1]-a[1]
        length = math.hypot(ux, uy)
        corners = [xy(p[0]-uy*t/length/MM, p[1]+ux*t/length/MM)
                   for p, t in [(a, -.7), (b, -.7), (b, 5.3), (a, 5.3)]]
        coords = ' '.join('%.2f,%.2f' % p for p in corners)
        out.append(f'<polygon points="{coords}" fill="#e46f43" stroke="#b0471a" '
                   'stroke-width="2" fill-opacity=".19"/>')
    if hole is not None:
        x, y = xy(*_xy(hole))
        radius = _size(hole)[2] * scale/2
        if radius:
            out.append(circle(x, y, radius, '#fff4d7', '#b36215', 2))
        out.append(f'<path d="M{x-10:.2f} {y:.2f}h20m-10 -10v20" stroke="#a55406" stroke-width="2"/>')
    out.append('</svg>')

    # Balanced left/right labels stay legible even when several pads coincide.
    anchors = sorted([(*xy(*_xy(p)), alias, name, color) for alias, name, p, color in marks])
    half = (len(anchors)+1)//2
    dots = []
    for side, subset in enumerate((anchors[:half], anchors[half:])):
        subset.sort(key=lambda m: m[1])
        edge = RIGHT+8 if side else LEFT-8
        start = edge if side else 8
        for (x, y, alias, net, color), label_y in zip(subset, _positions([m[1] for m in subset], height)):
            leader = f'M{edge} {label_y:.2f}L{x:.2f} {y:.2f}'
            out += [f'<path d="{leader}" fill="none" stroke="white" stroke-width="4.5"/>',
                    f'<path d="{leader}" fill="none" stroke="{color}" stroke-width="1.6"/>',
                    f'<g font-family="DejaVu Sans Mono, Noto Sans CJK SC, monospace"><title>{escape(_clean(alias+" · "+net))}</title>',
                    f'<rect x="{start}" y="{label_y-27:.1f}" width="132" height="54" rx="9" '
                    f'fill="white" stroke="{color}" stroke-width="1.2"/>',
                    _text(start+66, label_y-3, _short(alias, 10), 19, INK, 700, 'middle'),
                    _text(start+66, label_y+18, _short(net, 12), 15, color, 600, 'middle'),
                    '</g>']
            dots.append(circle(x, y, 7, 'none', 'white', 5))
            dots.append(circle(x, y, 7, 'none', color, 3))
    out.extend(dots)
    out += ['</g>', _text(18, total-16, '↑ Y   → X', 16, MUTED, 600),
            f'<path d="M{LEFT} {total-27}v10m0 -5h{gap:.2f}m0 -5v10" stroke="{INK}" stroke-width="2"/>',
            _text(LEFT+gap+9, total-16, f'{step:g} mm', 16),
            _text(WIDTH-14, total-16, ('虚框为元件范围示意 · ' if box else '') +
                  ('同网延至图外' if cropped else '同网含分支')+' · 线宽仅示意',
                  16, MUTED, 500, 'end'), '</svg>']
    return ''.join(out)
