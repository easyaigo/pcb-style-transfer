"""Offline comparison of annotated layout, BOM and two distinct CPL scopes."""
import argparse
import json
import math
from decimal import Decimal
from pathlib import Path
import re

from casebook import read_json

CODES = {"通过": 0, "回退": 1, "待查": 2}
SAMPLE = Path(__file__).resolve().parents[1] / "examples/field/population.json"


def valid_ref(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[A-Z]+[0-9]+[A-Z]*", value))


def rotation(value):
    """Normalize only numeric degrees, never a boolean, string or infinity."""
    if type(value) is int or (type(value) is float and math.isfinite(value)):
        if abs(value) <= 10**9:
            return Decimal(str(value)) % 360
    return None


def assess(data):
    blocked, missing = [], []
    if not isinstance(data, dict):
        data = {}
    if data.keys() - {"frame", "layout", "dnp", "bom", "cpl", "cpl_scope"}:
        missing.append("输入含未识别的字段，请检查摘要格式")
    scope = data.get("cpl_scope")
    if scope not in ("all", "fitted"):
        missing.append("请明确 CPL 覆盖全量位号 all 或实装位号 fitted")
        scope = None
    aligned = data.get("frame") == "normalized"
    if not aligned:
        missing.append("未确认两份坐标的面向和角度基准一致，跳过方向比较")

    # Track unusable reference sets separately from missing orientation fields.
    # A bad angle must not hide a proven wrong position in the pick list.
    complete = {}

    def rows(key):
        values = data.get(key)
        complete[key] = isinstance(values, list)
        if not complete[key]:
            missing.append(f"缺少 {key} 数组")
            return []
        return values

    def record(key, index, ref, row, target):
        if not valid_ref(ref):
            missing.append(f"{key} 第 {index} 项缺少可识别的单个位号")
            complete[key] = False
        elif ref in target:
            blocked.append(f"{key} 重复位号 {ref}")
        else:
            target[ref] = row

    def positions(key):
        result = {}
        for i, row in enumerate(rows(key), 1):
            obj = row if isinstance(row, dict) else {}
            if obj.keys() - {"ref", "side", "rotation"}:
                missing.append(f"{key} 第 {i} 项含未识别的字段")
            ref = obj.get("ref")
            record(key, i, ref, obj, result)
            if obj.get("side") not in ("T", "B"):
                missing.append(f"{key} 第 {i} 项缺少有效贴装面")
            if rotation(obj.get("rotation")) is None:
                missing.append(f"{key} 第 {i} 项缺少有效角度")
        return result

    layout, cpl = positions("layout"), positions("cpl")
    if not layout:
        complete["layout"] = False
        missing.append("缺少有效的版图基准")
    dnp, bom = {}, {}
    for i, ref in enumerate(rows("dnp"), 1):
        record("dnp", i, ref, None, dnp)
    for i, row in enumerate(rows("bom"), 1):
        obj = row if isinstance(row, dict) else {}
        if obj.keys() - {"refs", "qty"}:
            missing.append(f"bom 第 {i} 组含未识别的字段")
        refs, qty = obj.get("refs"), obj.get("qty")
        parts = [s.strip() for s in refs.split(",")] if isinstance(refs, str) else [""]
        for ref in parts:
            record("bom", i, ref, None, bom)
        if type(qty) is not int or qty < 1:
            missing.append(f"bom 第 {i} 组需要正整数数量")
        elif all(map(valid_ref, parts)) and len(parts) != qty:
            blocked.append(f"bom 第 {i} 组数量与位号数不符")

    for name, found in (("dnp", dnp), ("bom", bom), ("cpl", cpl)):
        if complete["layout"]:
            for ref in sorted(found.keys() - layout.keys()):
                blocked.append(f"{name} 出现版图外位号 {ref}")
        if name == "bom" or (name == "cpl" and scope == "fitted"):
            for ref in sorted(found.keys() & dnp.keys()):
                blocked.append(f"{name} 将空贴位 {ref} 列为实装")

    fitted = layout.keys() - dnp.keys() if complete["layout"] and complete["dnp"] else None
    if fitted is not None and not fitted:
        missing.append("没有实装位号，请另核是否为空板工单")
    expected = None
    if scope == "all" and layout:
        expected = layout.keys()
    elif scope == "fitted":
        expected = layout.keys() - dnp.keys() if complete["dnp"] else None
    required = layout.keys() - dnp.keys() if complete["dnp"] else None
    for name, wanted, actual in (("bom", required, bom), ("cpl", expected, cpl)):
        if complete[name] and wanted is not None:
            for ref in sorted(wanted - actual.keys()):
                blocked.append(f"{name} 遗漏 {ref}")

    if aligned:
        for ref in sorted(layout.keys() & cpl.keys()):
            a, b = layout[ref], cpl[ref]
            if a.get("side") in ("T", "B") and b.get("side") in ("T", "B") and a["side"] != b["side"]:
                blocked.append(f"{ref} 贴装面不一致")
            x, y = rotation(a.get("rotation")), rotation(b.get("rotation"))
            if x is not None and y is not None and abs((x - y + 900) % 360 - 180) > Decimal("0.000001"):
                blocked.append(f"{ref} 旋转角不一致")

    return dict(decision="回退" if blocked else "待查" if missing else "通过",
                blocked=blocked, missing=missing, cpl_scope=scope, frame_aligned=aligned,
                expected_fitted=sorted(fitted) if fitted is not None else None,
                checked_fields=["ref", "side", "rotation"] if aligned else ["ref"],
                bench_verified=False)


def main():
    parser = argparse.ArgumentParser(description="离线核对 BOM、CPL、预留空贴位和方向")
    parser.add_argument("file", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = assess(read_json(args.file))
    except (OSError, ValueError, RecursionError) as exc:
        result = dict(decision="待查", blocked=[], missing=[str(exc)], bench_verified=False)
    result["input_kind"] = "合成示例" if args.file.resolve() == SAMPLE else "输入摘要"
    result["not_checked"] = ["XY", "物料", "极性", "实物"]
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("合成示例" if args.file.resolve() == SAMPLE else "输入摘要")
        refs = result.get("expected_fitted")
        if refs is not None:
            print("预期实装", len(refs), "位 · CPL 范围", result.get("cpl_scope") or "未确认")
        for field, label in (("blocked", "冲突"), ("missing", "待查")):
            for reason in result[field]:
                print(f"{label} · {reason}")
        print(result["decision"], "· 仅核对位号、数量和方向，未复核 XY、物料或实物")
    return CODES[result["decision"]]


if __name__ == "__main__":
    raise SystemExit(main())
