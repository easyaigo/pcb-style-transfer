"""嘉立创板快照的显式走线测量。离线、无第三方依赖，坐标单位为 mil。

Routes(snapshot).path("J1.1", "J2.1") 返回同网最短平面中心线、直距（mm）
和该路径用来换层的过孔数。等长时优先少过孔。孔深不计入长度。
lines: [net,layer,x1,y1,x2,y2,width]。vias: [net,x,y,hole,diameter] 指通孔，
另附 start_layer,end_layer 时仅连接 copper_layers 物理顺序内的指定层段。
layout[ref]["pins"] 使用 PadNumber, Net, X, Y, Layer。层 12 跨层须有
Metallization=true。仅焊盘中心允许 0.15 mil 的读数偏差，计入路径长度。

仅对已知按 4 mil 网格布线的快照，可用 path(src, dst, grid=True) 复测。
先求普通路径。仅普通图无解时，才尝试端点局部补偿。mode 为 grid_terminal
时，trace_mm 是两落点间显式路径，added_mm 为两端补偿和，path_mm 是总估算。
terminals 逐脚给出落点、层、中心偏差和量法。程序不自行断言板子的网格。

不推断铺铜、线宽搭接、圆弧、器件内部或整块焊盘的导通关系。
no_explicit_path 仅表示图中证据不足，不能据此判定断路或替代 DRC。
"""
from collections import defaultdict
import heapq
from itertools import combinations
import math

MM = 0.0254
PAD_SNAP = 0.15
GRID_LIMIT = 3.0  # mil；4 mil 方格中心到最近格点最多约 2.83 mil
DIGITS = 6  # mil，统一交点坐标的数值精度
SCALE = 10 ** DIGITS


def _number(n):
    return type(n) in (int, float) and math.isfinite(n)


def _point(x, y):
    if not (_number(x) and _number(y)):
        raise ValueError("坐标必须是有限数值")
    return round(x, DIGITS), round(y, DIGITS)


def _cross(a, b, c):
    # Integer orientation keeps decimal T-junctions and collinear overlaps exact.
    x, y = round(a[0]*SCALE), round(a[1]*SCALE)
    return ((round(b[0]*SCALE)-x)*(round(c[1]*SCALE)-y) -
            (round(b[1]*SCALE)-y)*(round(c[0]*SCALE)-x))


def _intersection(a, b, c, d):
    """同层两条线段的交点。重合段按公共的两个端点切开。"""
    for axis in (0, 1):
        if (max(a[axis], b[axis]) < min(c[axis], d[axis]) or
                max(c[axis], d[axis]) < min(a[axis], b[axis])):
            return ()
    ac, ad = _cross(a, b, c), _cross(a, b, d)
    ca, cb = _cross(c, d, a), _cross(c, d, b)
    if ac * ad > 0 or ca * cb > 0:
        return ()
    if ac == ad:
        return sorted((a, b, c, d))[1:3]
    t = ac / (ac-ad)
    return (_point(c[0]+t*(d[0]-c[0]), c[1]+t*(d[1]-c[1])),)


def _project(p, a, b):
    dx, dy = b[0]-a[0], b[1]-a[1]
    t = ((p[0]-a[0])*dx + (p[1]-a[1])*dy) / (dx*dx + dy*dy)
    t = min(1, max(0, t))
    return _point(a[0]+t*dx, a[1]+t*dy)


def _connect(graph, a, b, vias=0):
    if a != b:
        length = math.dist(a[1], b[1])
        graph[a].append((b, length, vias))
        graph[b].append((a, length, vias))


def _split_layer(graph, layer, segments, terminals, extra=()):
    cuts = [{a, b} for a, b in segments]
    # Supplemental terminals split only their own segment. They are never
    # snap targets, physical through-holes or new edges between tracks.
    for i, q in extra:
        cuts[i].add(q)
    # Sweep in X so unrelated parts of a large net need no pairwise tests.
    active = []
    for i, (a, b) in sorted(enumerate(segments), key=lambda row: row[1][0]):
        active = [j for j in active if segments[j][1][0] >= a[0]]
        for j in active:
            points = _intersection(a, b, *segments[j])
            cuts[i].update(points)
            cuts[j].update(points)
        active.append(i)

    # A via must lie on a centreline. A rounded pad coordinate can reach one
    # nearest point on each allowed layer. Do not guess between tied tracks.
    for p, tolerance in terminals.items():
        hits = defaultdict(list)
        for i, (a, b) in enumerate(segments):
            if (not a[0]-tolerance <= p[0] <= b[0]+tolerance or
                    not min(a[1], b[1])-tolerance <= p[1] <= max(a[1], b[1])+tolerance):
                continue
            q = _project(p, a, b)
            if math.dist(p, q) <= tolerance + 1e-9:
                hits[q].append(i)
        if hits:
            nearest = min(math.dist(p, q) for q in hits)
            choices = [q for q in hits if math.dist(p, q) <= nearest + 1e-9]
            if len(choices) == 1:
                q = choices[0]
                for i in hits[q]:
                    cuts[i].add(q)
                _connect(graph, (layer, p), (layer, q))
    for points in cuts:
        ordered = sorted(points)
        for a, b in zip(ordered, ordered[1:]):
            _connect(graph, (layer, a), (layer, b))


def _shortest(graph, start, target):
    best = {start: (0.0, 0)}
    queue = [(0.0, 0, start)]
    while queue:
        dist, count, p = heapq.heappop(queue)
        if (dist, count) != best[p]:
            continue
        if p == target:
            return round(dist * MM, 5), count
        for q, length, vias in graph.get(p, ()):
            cost = (dist + length, count + vias)
            if q not in best or cost < best[q]:
                best[q] = cost
                heapq.heappush(queue, (*cost, q))
    return None, None


def _grid_radius(shape):
    """旋转不改变内切圆。拒绝尺寸未知、自定义或未支持的形状。"""
    if (not isinstance(shape, (list, tuple)) or len(shape) < 3
            or shape[0] not in ('RECT', 'OVAL', 'ELLIPSE')
            or not all(_number(v) and v > 0 for v in shape[1:3])):
        return 0
    return min(GRID_LIMIT, min(shape[1:3])/2)


def _terminal(center, layer, segments, radius):
    """同一层仅取唯一最近点。分叉处同一个坐标的多个命中合为一个。"""
    candidates = defaultdict(list)
    for index, (a, b) in enumerate(segments):
        q = _project(center, a, b)
        if math.dist(center, q) <= radius:
            candidates[q].append(index)
    if not candidates:
        return None
    distance = min(math.dist(center, q) for q in candidates)
    nearest = [q for q in candidates if math.dist(center, q) <= distance + 1e-5]
    if len(nearest) != 1:
        return None
    q = nearest[0]
    kind = 'endpoint' if any(q in segments[i] for i in candidates[q]) else 'projection'
    gap = round(distance, 5)
    report = dict(layer=layer, xy_mil=q, gap_mil=gap, gap_mm=round(gap*MM, 5), kind=kind)
    return (layer, q), candidates[q], report


class Routes:
    """按网络延迟构图。路径不存在或引脚无法唯一识别时，path_mm 和 vias 为空。"""

    def __init__(self, d):
        layers = d.get('copper_layers')
        if layers is None:
            layers = [row['layerId'] for row in d.get('stack', {}).get('layers', [])
                      if row.get('kind') == 'copper']
        if (not layers or any(type(x) is not int or x <= 0 or x == 12 for x in layers)
                or len(layers) != len(set(layers))):
            raise ValueError("请按物理顺序提供不重复的铜层 ID")
        self.layers = tuple(layers)
        self.pins = defaultdict(list)
        self._radii = {}
        self._segments = defaultdict(lambda: defaultdict(list))
        self._contacts = defaultdict(list)
        self._graphs = {}
        self._unknown = set()

        for ref, part in d['layout'].items():
            for pin in part['pins']:
                alias = str(ref) + '.' + str(pin['PadNumber'])
                net = pin.get('Net')
                p = _point(pin['X'], pin['Y'])
                layer = pin.get('Layer')
                allowed = ()
                if type(layer) is int and layer in self.layers:
                    allowed = (layer,)
                elif (type(layer) is int and layer == 12 and pin.get('Metallization') is True
                      and ('Hole' not in pin or pin['Hole'])):
                    allowed = self.layers
                self.pins[alias].append((net, p, allowed))
                self._radii[alias] = _grid_radius(pin.get('Pad'))
                if net and allowed:
                    self._contacts[net].append((p, allowed, 0))
                elif net:
                    self._unknown.add(net)

        for net, layer, x, y, u, v, width in d['lines']:
            if not net:
                continue
            if type(layer) is not int or layer not in self.layers:
                self._unknown.add(net)
                continue
            if not _number(width) or width <= 0:
                raise ValueError("显式走线宽度必须大于零")
            a, b = sorted((_point(x, y), _point(u, v)))
            if a != b:
                self._segments[net][layer].append((a, b))

        for net, x, y, hole, diameter, *span in d['vias']:
            if not net:
                continue
            if not (_number(hole) and _number(diameter) and 0 < hole < diameter):
                raise ValueError("过孔孔径与外径无效")
            allowed = self.layers
            if span:
                if len(span) != 2 or any(type(k) is not int or k not in self.layers for k in span):
                    self._unknown.add(net)
                    continue
                start, end = sorted(self.layers.index(k) for k in span)
                allowed = self.layers[start:end+1]
            self._contacts[net].append((_point(x, y), allowed, 1))

    def _build(self, net, extra=None):
        graph = defaultdict(list)
        terminals = defaultdict(dict)
        for p, allowed, count in self._contacts[net]:
            for layer in allowed:
                tolerance = 0.0 if count else PAD_SNAP
                terminals[layer][p] = max(tolerance, terminals[layer].get(p, 0.0))
            for a, b in combinations(allowed, 2):
                _connect(graph, (a, p), (b, p), count)
        for layer, segments in self._segments[net].items():
            _split_layer(graph, layer, segments, terminals[layer],
                         extra.get(layer, ()) if extra else ())
        return graph

    def _strict(self, src, dst):
        """给定两个 '位号.焊盘号'，不跨网络相加。空值表示待查。"""
        out = dict(net=None, direct_mm=None, path_mm=None, vias=None, status='missing_pin')
        ends = [self.pins.get(k) for k in (src, dst)]
        if not all(ends):
            return out
        if any(len(e) != 1 for e in ends):
            return dict(out, status='ambiguous_pin')
        (net, a, la), (other, b, lb) = (e[0] for e in ends)
        if any(not isinstance(n, str) or not n.strip() for n in (net, other)):
            return dict(out, status='unassigned_net')
        if net != other:
            return dict(out, status='different_net')
        out.update(net=net, direct_mm=round(math.dist(a, b)*MM, 5))
        if not la or not lb:
            return dict(out, status='unknown_layer')
        if net not in self._graphs:
            self._graphs[net] = self._build(net)
        length, count = _shortest(self._graphs[net], (la[0], a), (lb[0], b))
        if length is None:
            return dict(out, status='unknown_layer' if net in self._unknown else 'no_explicit_path')
        return dict(out, path_mm=length, vias=count, status='ok')

    def path(self, src, dst, *, grid=False):
        """普通模式原样返回。grid=True 额外返回量法、逐端补偿和原始线长。"""
        if type(grid) is not bool:
            raise TypeError("grid 必须是布尔值")
        out = self._strict(src, dst)
        if not grid:
            return out
        strict = out['status'] == 'ok'
        out.update(mode='original_graph' if strict else out['status'],
                   trace_mm=out['path_mm'], added_mm=0.0 if strict else None, terminals=None)
        if out['status'] != 'no_explicit_path':
            return out
        net = out['net']
        nodes, cuts, reports = {}, defaultdict(list), {}
        for key in (src, dst):
            _, center, layers = self.pins[key][0]
            radius = self._radii[key]
            if not radius:
                return dict(out, mode='no_unique_terminal')
            nodes[key] = []
            for layer in layers:
                hit = _terminal(center, layer, self._segments[net].get(layer, ()), radius)
                if hit:
                    node, indices, evidence = hit
                    nodes[key].append(node)
                    reports[key, node] = evidence
                    cuts[layer].extend((i, node[1]) for i in indices)
            if not nodes[key]:
                return dict(out, mode='no_unique_terminal')

        # Keep the strict cache intact. Both correction distances are added
        # outside the graph, so a third pin cannot become an implicit bridge.
        graph = self._build(net, cuts)
        best = None
        for a in nodes[src]:
            for b in nodes[dst]:
                trace, count = _shortest(graph, a, b)
                if trace is None:
                    continue
                x, y = reports[src, a], reports[dst, b]
                extra = (x['gap_mil'] + y['gap_mil']) * MM
                total = round(trace + extra, 5)
                if total < out['direct_mm'] - .00002:
                    continue
                if best is None or (total, count) < (best['path_mm'], best['vias']):
                    best = dict(out, mode='grid_terminal', status='ok', path_mm=total,
                                trace_mm=trace, added_mm=round(extra, 5), vias=count,
                                terminals={src: x, dst: y})
        return best if best is not None else out
