"""Review one axis-aligned extraction path. No EDA writes or solid-body claims."""
import argparse
import json
from decimal import Decimal
from pathlib import Path

from casebook import read_json


CODES = {"通过": 0, "回退": 1, "待查": 2}
DIRECTIONS = ("+x", "-x", "+y", "-y", "+z", "-z")
FIELDS = {"unit", "part", "required_direction", "actual_direction", "travel",
          "clearance", "moving", "expected", "obstacles", "empty_confirmed"}


def number(value):
    """Limit the decimal range so clearance comparisons stay exact after JSON decoding."""
    if type(value) in (int, float):
        d = Decimal(str(value))
        if d.is_finite() and abs(d) <= 10**9 and d.as_tuple().exponent >= -9:
            return d
    return None


def identifier(value):
    return isinstance(value, str) and value and value.strip() == value


def box(raw, label, missing):
    if not isinstance(raw, list) or len(raw) != 6:
        missing.append(f"{label} 需要六个边界坐标")
        return None
    values = list(map(number, raw))
    for axis in range(3):
        lo, hi = values[axis], values[axis+3]
        if lo is None or hi is None:
            missing.append(f"{label} {'xyz'[axis]} 轴边界待补")
            if axis < 2:
                return None
            values[2] = values[5] = None
        elif hi <= lo:
            missing.append(f"{label} {'xyz'[axis]} 轴上下界颠倒或重合")
            return None
    return values


def summary(blocked, missing, sweep=None, checks=None):
    decision = "回退" if blocked else "待查" if missing else "通过"
    return dict(decision=decision, blocked=blocked, missing=missing,
                swept_mm=[float(x) if x is not None else None for x in sweep] if sweep else None,
                checks=checks or [], bench_verified=False)


def contact_span(start, fixed, direction, travel):
    """Closed interval of travel distances where both axis-aligned boxes touch."""
    axis = "xyz".index(direction[1])
    for i in range(3):
        if i != axis and (start[i+3] < fixed[i] or fixed[i+3] < start[i]):
            return None
    enter = fixed[axis] - start[axis+3]
    leave = fixed[axis+3] - start[axis]
    if direction[0] == "-":
        enter, leave = -leave, -enter
    enter, leave = max(Decimal(0), enter), min(travel, leave)
    return [float(enter), float(leave)] if enter <= leave else None


def explain(check):
    span = check.get("contact_mm")
    if span is not None:
        lo, hi = span
        at = str(lo) if lo == hi else f"{lo} 至 {hi}"
        return f"{check['id']} · 从插入位置沿拔出方向移动 {at} mm 时，包络接触或重叠"
    if check.get("shortfall_mm") is not None:
        return f"{check['id']} · 虽有间隙，离要求的最小余量还差 {check['shortfall_mm']} mm"
    return ""


def assess(data):
    blocked, missing, checks = [], [], []
    if not isinstance(data, dict):
        return summary([], ["需要完整的运动件和邻件资料"])
    if set(data) - FIELDS:
        missing.append("存在未识别字段，请核对输入格式")
    part = data.get("part")
    if not identifier(part):
        missing.append("运动件标识缺失或无效")
    required, actual = data.get("required_direction"), data.get("actual_direction")
    if required not in DIRECTIONS or actual not in DIRECTIONS:
        missing.append("需要图纸预期和实装朝向，使用 ±x、±y 或 ±z")
    elif required != actual:
        blocked.append(f"{part} 拔出方向 {actual} 与预期 {required} 不符")

    if data.get("unit") != "mm":
        return summary(blocked, missing + ["需要统一的板级毫米坐标，unit 应为 mm"])
    travel, clearance = number(data.get("travel")), number(data.get("clearance"))
    if travel is None or travel <= 0:
        missing.append("缺少正的完整拔出行程")
    if clearance is None or clearance < 0:
        missing.append("缺少有效的非负余量")
        clearance = None
    sweep = box(data.get("moving"), "运动件", missing)
    start = sweep[:] if sweep else None
    full = bool(sweep) and actual in DIRECTIONS and travel is not None and travel > 0
    # The inserted position alone can already prove a conflict.
    if full:
        axis = "xyz".index(actual[1])
        end = axis + (3 if actual[0] == "+" else 0)
        if sweep[end] is not None:
            sweep[end] += travel if actual[0] == "+" else -travel

    expected, rows = data.get("expected"), data.get("obstacles")
    if not isinstance(expected, list) or not all(map(identifier, expected)):
        missing.append("缺少独立的预期邻件标识清单")
        expected = []
    if len(set(expected)) != len(expected) or part in expected:
        missing.append("预期清单中有重复项或运动件自身")
    if not isinstance(rows, list):
        missing.append("缺少邻件记录列表")
        rows = []
    if not expected and data.get("empty_confirmed") is not True:
        missing.append("未确认扫掠范围内没有邻件")
    if "empty_confirmed" in data and (type(data["empty_confirmed"]) is not bool
                                      or (data["empty_confirmed"] and (rows or expected))):
        missing.append("空清单声明无效或与邻件冲突")
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or not identifier(row.get("id")):
            missing.append("无效的邻件记录或标识")
            continue
        name = row["id"]
        if name == part:
            missing.append(f"{name} 不能同时作为运动件和邻件")
            continue
        if name in seen or set(row) != {"id", "box"}:
            missing.append(f"{name} 邻件记录重复或格式不符")
        seen.add(name)
        obstacle = box(row.get("box"), name, missing)
        if not sweep or not obstacle:
            continue
        # Positive gaps indicate separation. A zero gap on the last separating axis is contact.
        gaps = [max(obstacle[i] - sweep[i+3], sweep[i] - obstacle[i+3])
                if sweep[i] is not None and obstacle[i] is not None else None
                for i in range(3)]
        xy = max(gaps[:2]) <= 0
        gap = max(gaps) if gaps[2] is not None else None
        if gap is None:
            result = "平面相交或相切，高度待查" if xy else "高度待查"
        elif gap < 0:
            result = "扫掠包络重叠"
        elif gap == 0:
            result = "扫掠包络擦边"
        elif clearance is None:
            result = "余量待查"
        elif gap < clearance:
            result = f"轴向净距 {gap} mm 不足 {clearance} mm"
        else:
            result = "高度错开" if xy else "分离"
        if not full:
            result = "仅插入起点 · " + result.replace("扫掠包络", "包络")
        if gap is not None and (gap <= 0 or (clearance is not None and gap < clearance)):
            blocked.append(f"{name} {result}")
        span = None
        shortfall = None
        if full and gap is not None:
            span = contact_span(start, obstacle, actual, travel)
            if clearance is not None and 0 < gap < clearance:
                shortfall = float(clearance - gap)
        checks.append(dict(id=name, xy_overlap=xy, result=result, contact_mm=span,
                           shortfall_mm=shortfall,
                           gaps_mm=[float(g) if g is not None else None for g in gaps]))
    for name in sorted(set(expected) - seen):
        missing.append(f"缺少预期邻件 {name}")
    for name in sorted(seen - set(expected)):
        missing.append(f"邻件 {name} 未列入预期清单")
    return summary(blocked, missing, sweep if full else None, checks)


def main():
    parser = argparse.ArgumentParser(description="按统一板级坐标复核插拔方向和扫掠空间")
    parser.add_argument("file", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        report = assess(read_json(args.file))
    except (ValueError, OSError, RecursionError) as exc:
        report = summary([], [str(exc)])
    report["input_kind"] = "合成示例" if args.file.resolve() == Path(__file__).resolve().parents[1]/"examples/field/access.json" else "输入摘要"
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(report["input_kind"], "矩形包络预检 · 未核验实物装配")
        print("扫掠边界 / mm", report["swept_mm"])
        for check in report["checks"]:
            print(check["id"], check["result"], "各轴间隔 / mm", check["gaps_mm"])
            if explain(check):
                print("  " + explain(check))
        for reason in report["blocked"] + report["missing"]:
            print("  " + reason)
        print(report["decision"])
    return CODES[report["decision"]]


if __name__ == "__main__":
    raise SystemExit(main())
