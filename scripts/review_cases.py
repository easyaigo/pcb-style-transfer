#!/usr/bin/env python3
"""Recompute eight review examples from a small set of recorded measurements."""
import argparse
import json
import math
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "examples/review/measurements.json"


def values(v, count=2, *, integer=False, signed=False):
    if not isinstance(v, list) or len(v) != count:
        raise ValueError(f"需要 {count} 个测量值")
    for n in v:
        if (type(n) not in (int, float) or not math.isfinite(n)
                or (integer and type(n) is not int) or (not signed and n < 0)):
            raise ValueError("数据缺失或单位不符")
    return v


def delta(v):
    return round(v[1] - v[0], 5)


def mm(v):
    a, b = values(v, signed=True)
    return f"{a:.2f} → {b:.2f} mm"


def gate_rows(legs):
    """Each route includes its own path over the common trunk, but no resistor body."""
    if not isinstance(legs, list) or len(legs) != 6:
        raise ValueError("缺少六路记录")
    rows = []
    for a, b in legs:
        lengths = [round(sum(values(leg)), 5) for leg in (a, b)]
        rows.append(dict(totals_mm=lengths, spread_mm=abs(delta(lengths))))
    return rows


def protection(pads):
    for key in ("U9.3", "U9.4"):
        values(pads[key])
    result = []
    for t in (0, 1):
        best = min(pads[k][t] for k in ("U9.3", "U9.4"))
        tied = [k for k in ("U9.3", "U9.4") if pads[k][t] == best]
        result.append(dict(pads=tied, mm=best))
    return result


def check_grounds(domains):
    """Evaluate only the two domain summaries, not the original copper images."""
    if len(domains) != 2:
        raise ValueError("缺少两路浮地摘要")
    for item in domains:
        values([item[k] for k in ("pins", "groups", "other_networks")], 3, integer=True)
    if any(d["other_networks"] for d in domains):
        return "混网拦截"
    if any(d["pins"] != 8 or d["groups"] != 1 for d in domains):
        return "引脚或连通组异常"
    return "两路摘要未见异常"


def review(data):
    cases = []

    def add(title, kind, result, verify, **metrics):
        cases.append(dict(title=title, evidence=kind, result=result, verify=verify,
                          metrics=metrics))

    g = data["gate"]
    versions = [gate_rows(g[k]) for k in ("first_legs_mm", "fork_legs_mm")]
    spread = [v[1]["spread_mm"] for v in versions]
    worst = [max(r["spread_mm"] for r in v) for v in versions]
    vias = values(g["vias"], integer=True)
    add("双栅极", "同布局试验", f"第 2 路两支差 {mm(spread)}，六路最大差 {mm(worst)}",
        "另查源极回流、门极波形及其它网绕行", channels=versions,
        ch2_net_delta_mm=delta(values(g["ch2_net_mm"])), max_spread_mm=worst,
        ntdc_delta_mm=delta(values(g["ntdc_mm"])), via_delta=delta(vias))

    near = protection(data["debug"])
    labels = [" / ".join(d["pads"]) + f" ({d['mm']:.2f} mm)" for d in near]
    add("接口保护", "同网双端", "最近保护脚 " + " → ".join(labels),
        "另查电源、泄放回路和静电测试", nearest=near,
        fixed_pin_delta_mm=delta(data["debug"]["U9.3"]),
        nearest_delta_mm=delta([d["mm"] for d in near]))

    bank = data["input"]
    old = sum(values(bank["old_nF"], 3))
    added = sum(values(bank["added_nF"], 3))
    nominal = [old / 1000, (old + added) / 1000]
    add("输入滤波", "历史修正", f"标称 {nominal[0]:g} → {nominal[1]:g} µF",
        "另查工作偏压下有效容量及输入纹波", nominal_uF=nominal, effective_uF=None,
        corrected_boards_vin_mm=values(bank["vin_cap_mm"]))

    fb = data["feedback"]
    top, bottom = values(fb["upper_mm"]), values(fb["lower_mm"])
    add("降压反馈", "路径估算", f"上臂 {mm(top)}，下臂 {mm(bottom)}",
        "复查开关节点与取样回路", branch_delta_mm=[delta(top), delta(bottom)],
        net_delta_mm=delta(values(fb["net_mm"])),
        top_trace_gap_mm=values(fb["top_edge_gap_mm"]))

    x = data["crystal"]
    via = values(x["vias"], integer=True)
    add("晶体负载", "路径估算", f"过孔 {via[0]} → {via[1]}，晶体至电容 {mm(x['xtal_load_mm'])}",
        "复查负载、回流和起振", via_delta=delta(via),
        path_delta_mm={k: delta(values(x[k])) for k in
                       ("mcu_xtal_mm", "xtal_load_mm", "mcu_load_mm")})

    caps = [values(data["vcap"][k]) for k in ("vcap1_mm", "vcap2_mm")]
    add("主控稳压", "路径估算", f"VCAP1 {mm(caps[0])}，VCAP2 {mm(caps[1])}",
        "核对电容规格与稳压器启动", path_delta_mm=list(map(delta, caps)))

    normal, injected = [check_grounds(data["ground"][key]) for key in ("reference", "injected")]
    add("独立浮地", "故障注入", f"参考文件{normal}，铜桥副本{injected}",
        "逐路核对偏置和回流", reference=normal, injected=injected)

    mil = values(data["mount"]["gap_mil"], signed=True)
    add("安装孔", "机械预警", "孔边至丝印包围盒的名义间隔 " + mm([n * 0.0254 for n in mil]),
        "按实物外形、螺钉和工具空间核对", overlap=[n < 0 for n in mil],
        gap_mm=[round(n * 0.0254, 5) for n in mil])
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="输出完整计算结果")
    args = parser.parse_args()
    try:
        cases = review(json.loads(DATA.read_text(encoding="utf-8")))
    except (KeyError, ValueError, TypeError, OverflowError, OSError) as exc:
        parser.exit(2, f"证据不足，停止复算。{exc}\n")
    if args.json:
        print(json.dumps({"bench_verified": False, "cases": cases}, ensure_ascii=False, indent=2))
    else:
        print("八例离线复算 · 使用工程测量摘要，未运行 EDA 或实物测试")
        for i, c in enumerate(cases, 1):
            print(f"{i:02d} {c['title']}［{c['evidence']}］{c['result']}。{c['verify']}。")


if __name__ == "__main__":
    main()
