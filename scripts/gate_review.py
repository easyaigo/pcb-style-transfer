#!/usr/bin/env python3
"""在同一布局的两组六路驱动测量摘要上，按本次预算比较双栅极路径。"""
import argparse
import json
from pathlib import Path

from review_cases import DATA, delta, gate_rows, values


def assess(gate, *, vias=None, detour=None, spread=None):
    """Inputs follow measurements.json. Limits are inclusive and have no defaults."""
    limits = {"added_vias": vias, "ntdc_detour_mm": detour, "max_spread_mm": spread}
    for key, value in limits.items():
        if value is not None:
            values([value], 1, integer=key == "added_vias")

    first, fork = [gate_rows(gate[key]) for key in ("first_legs_mm", "fork_legs_mm")]
    for row in first + fork:
        values(row["totals_mm"])  # A sum of finite segments can still overflow.
    worst = [max(row["spread_mm"] for row in rows) for rows in (first, fork)]
    values(worst)
    via_counts = values(gate["vias"], integer=True)
    ntdc = values(gate["ntdc_mm"])
    added, extra = delta(via_counts), delta(ntdc)
    longer = [
        f"{i}{leg}" for i, (a, b) in enumerate(zip(first, fork), 1)
        for leg, x, y in zip("AB", a["totals_mm"], b["totals_mm"]) if y > x
    ]
    missing = [name for name, val in (("--vias", vias), ("--detour", detour),
                                      ("--spread", spread)) if val is None]
    over = []
    if vias is not None and added > vias:
        over.append("新增过孔")
    if detour is not None and extra > detour:
        over.append("NTDC 绕行")
    if spread is not None and worst[1] > spread:
        over.append("分叉版最大差")

    if missing:
        decision, reason = "待查", "请指定本次上限 " + " ".join(missing)
    elif over:
        reason = "、".join(over) + "超限"
        if worst[0] > spread:
            decision, reason = "待查", reason + "，首绘最大差也超限"
        else:
            decision = "保留首绘"
    elif worst[1] >= worst[0]:
        decision, reason = "保留首绘", "分叉版未降低六路最大差"
    elif longer:
        decision, reason = "待查", "最大差下降，但以下支路变长 " + "、".join(longer)
    else:
        decision, reason = "分叉候选", "满足本次预算，六路最大差降低且各支路均未变长"
    return dict(decision=decision, reason=reason, limits=limits, first=first, fork=fork,
                max_spread_mm=worst, vias=via_counts, via_delta=added, ntdc_mm=ntdc,
                ntdc_delta_mm=extra, longer_branches=longer, bench_verified=False)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data", type=Path, default=DATA, help="含 gate 对象的测量摘要 JSON")
    cli.add_argument("--vias", type=int, help="全板允许新增的过孔数")
    cli.add_argument("--detour", type=float, help="NTDC 允许增加的长度（mm）")
    cli.add_argument("--spread", type=float, help="任一路 A、B 两支允许的最大长度差（mm）")
    cli.add_argument("--json", action="store_true")
    args = cli.parse_args()
    try:
        gate = json.loads(args.data.read_text(encoding="utf-8"))["gate"]
        r = assess(gate, vias=args.vias, detour=args.detour, spread=args.spread)
    except (OSError, KeyError, ValueError, TypeError, OverflowError) as exc:
        cli.exit(2, f"请核查测量摘要和非负预算。{exc}\n")
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2, allow_nan=False))
        return
    print("六路双栅极 · 首绘 A / B → 分叉 A / B（mm）")
    for i, (a, b) in enumerate(zip(r["first"], r["fork"]), 1):
        left, right = [f"{x:.2f} / {y:.2f}" for x, y in (a["totals_mm"], b["totals_mm"])]
        print(f"{i:02d}  {left} → {right}   差 {a['spread_mm']:.2f} → {b['spread_mm']:.2f}")
    print("最大差 %.5f → %.5f mm" % tuple(r["max_spread_mm"]))
    print(f"全板过孔 {r['vias'][0]} → {r['vias'][1]}   NTDC {r['ntdc_delta_mm']:+.5f} mm")
    print(f"{r['decision']} · {r['reason']}")
    print("仅复算显式走线。源极回流和实测栅源波形仍需复核。")


if __name__ == "__main__":
    main()
