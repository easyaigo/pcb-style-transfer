"""Check TwinQuartz top-layer centrelines against pad centres, not copper clearances."""
import argparse
from collections import defaultdict
from itertools import combinations
import json
import math
from pathlib import Path
import sys

SIGNALS = ("IN_A", "OUT_A", "IN_B", "OUT_B")
# Snap reopened CAD noise to 0.00001 mil. Double the integer grid so diagonals
# that intersect halfway between two grid points still have an exact vertex.
SCALE = 200000


def _number(n):
    return type(n) in (int, float) and math.isfinite(n)


def _point(x, y):
    if not all(_number(v) and abs(v) <= 100000 for v in (x, y)):
        raise ValueError("焊盘或走线坐标异常")
    return tuple(2 * round(v * (SCALE // 2)) for v in (x, y))


def _cross(a, b):
    return a[0]*b[1] - a[1]*b[0]


def _diff(a, b):
    return a[0]-b[0], a[1]-b[1]


def _on(p, a, b):
    return min(a, b) <= p <= max(a, b) and _cross(_diff(p, a), _diff(b, a)) == 0


def _contacts(a, b, c, d):
    """Return a crossing point, both overlap limits or the empty set."""
    r, s = _diff(b, a), _diff(d, c)
    det = _cross(r, s)
    if not det:
        return {p for p in (a, b, c, d) if _on(p, a, b) and _on(p, c, d)}
    t = _cross(_diff(c, a), s)
    p = tuple(x + t*v//det for x, v in zip(a, r))
    return {p} if _on(p, a, b) and _on(p, c, d) else set()


def _check_graph(net, pads, pieces):
    graph = defaultdict(set)
    for vertices in pieces:
        ordered = sorted(vertices)  # x is monotone, except verticals sorted by y
        for a, b in zip(ordered, ordered[1:]):
            graph[a].add(b)
            graph[b].add(a)
    if not pads.issubset(graph):
        raise ValueError(net + " 有焊盘中心未接入走线")
    seen, todo = set(), [next(iter(pads))]
    while todo:
        p = todo.pop()
        if p not in seen:
            seen.add(p)
            todo.extend(graph[p] - seen)
    if not pads <= seen:
        raise ValueError(net + " 的焊盘间存在断路")
    if len(seen) != len(graph):
        raise ValueError(net + " 含孤立线段")
    if any(len(neighbors) == 1 and p not in pads for p, neighbors in graph.items()):
        raise ValueError(net + " 含未接焊盘的悬空端")
    return sum(len(neighbors) >= 3 for neighbors in graph.values())


def audit_traces(layout, lines):
    """Return per-net geometry, raising ValueError for incomplete connectivity."""
    pads = {}
    for part in layout.values():
        for _, net, x, y in part["pins"]:
            p = _point(x, y)
            if net not in SIGNALS + ("GND_A", "GND_B") or p in pads:
                raise ValueError("焊盘网名未知或中心重叠")
            pads[p] = net
    routes = []
    paths = {n: [] for n in SIGNALS}
    lengths = dict.fromkeys(SIGNALS, 0.0)
    for net, layer, x, y, u, v, width in lines:
        if (net not in SIGNALS or type(layer) is not int or layer != 1
                or not _number(width) or width <= 0):
            raise ValueError("仅支持四个信号网的顶层正宽度走线")
        a, b = _point(x, y), _point(u, v)
        dx, dy = _diff(a, b)
        if a == b or (dx and dy and abs(dx) != abs(dy)):
            raise ValueError(net + " 出现零长或非直角、非 45° 线段")
        vertices = {a, b}
        for p, owner in pads.items():
            if _on(p, a, b):
                if owner != net:
                    raise ValueError(f"{net} 穿过异网 {owner} 的焊盘中心")
                vertices.add(p)
        routes.append((net, a, b, vertices))
        paths[net].append(vertices)
        lengths[net] += math.hypot(dx, dy) * .0254 / SCALE

    for (left, a, b, va), (right, c, d, vb) in combinations(routes, 2):
        contacts = _contacts(a, b, c, d)
        if contacts and left != right:
            raise ValueError(f"异网走线相交或接触：{left} 与 {right}")
        if len(contacts) > 1:
            raise ValueError(left + " 有重复或重叠线段")
        va.update(contacts)
        vb.update(contacts)

    report = {}
    for net in SIGNALS:
        points = {p for p, owner in pads.items() if owner == net}
        if len(points) != 4:
            raise ValueError(f"{net} 应有 4 个信号焊盘，读到 {len(points)} 个")
        branches = _check_graph(net, points, paths[net])
        report[net] = dict(pads=len(points), segments=len(paths[net]), branches=branches,
                           length_mm=round(lengths[net], 5))
    return report


def main():
    cli = argparse.ArgumentParser(description="TwinQuartz 顶层信号线离线检查")
    cli.add_argument("snapshot", type=Path, help="重开快照 recheck.json")
    cli.add_argument("--demo-break", action="store_true", help="仅在内存中移除一段 IN_A")
    args = cli.parse_args()
    print("检查顶层走线与焊盘中心，不代替原生 DRC 或制造铜图检查。", flush=True)
    try:
        data = json.loads(args.snapshot.read_text(encoding="utf-8"))
        lines = data["lines"]
        if args.demo_break:
            audit_traces(data["layout"], lines)
            # Remove the first segment at a terminal pad on the input header.
            first = min((r for r in lines if r[0] == "IN_A"), key=lambda r: min(r[3], r[5]))
            lines.remove(first)
            print("故障演示 · 内存中移除 IN_A 接口端一段，原始文件不变。", flush=True)
        report = audit_traces(data["layout"], lines)
    except (OSError, ValueError, TypeError, AttributeError, KeyError, OverflowError) as e:
        print("拦截 · " + str(e), file=sys.stderr)
        return 1
    for net, s in report.items():
        print(f"{net:5}  {s['pads']} 个焊盘  {s['segments']} 段  "
              f"{s['branches']} 个分支点  {s['length_mm']:.5f} mm")
    print("通过 · 四网各自连通，未发现孤段、悬空端或异网中心线接触。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
