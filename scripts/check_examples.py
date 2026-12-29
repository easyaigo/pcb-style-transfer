#!/usr/bin/env python3
"""Run all offline examples through the actual command-line interface."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(name, *options):
    cmd = [sys.executable, "-B", str(ROOT / "scripts/trial.py"),
           str(ROOT / "examples" / (name + ".json")), "--json", *options]
    return json.loads(subprocess.check_output(cmd, timeout=15))


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def choice():
    off, on = run("01_choice", "--no-style"), run("01_choice")
    require([r["decision"] for r in (off, on)] == ["推荐", "推荐"], "未推荐任何候选")
    require([r["selected"] for r in (off, on)] == ["A", "B"], "偏好开关未切换推荐")
    require({c["id"]: c["style"]["hits"] for c in on["candidates"]} == {"A": 3, "B": 6},
            "偏好计数不符")
    return "关闭偏好选 A，开启选 B，分别命中 3/6 与 6/6"


def reject():
    r = run("02_reject")
    c, = r["candidates"]
    require(r["selected"] is None and r["decision"] == "回退" and c["id"] == "C",
            "风险方案被放行")
    require(set(c["blocked"]) == {"J5 移位", "飞线增加", "独立铜区混网"},
            "冲突原因不完整")
    return "C 回退，发现 J5 移位、飞线增加和独立铜区混网"


def review():
    r = run("03_review")
    c, = r["candidates"]
    require(r["selected"] is None and r["decision"] == "待查" and c["id"] == "D",
            "缺少证据时错误放行或拒绝")
    require(c["missing"] == ["重开复核/drc"] and not c["blocked"], "漏检重开 DRC")
    return "D 待查，缺少重开后的 DRC"


def main():
    tests = [choice, reject, review]
    passed = 0
    for i, case in enumerate(tests, 1):
        try:
            print(f"PASS {i} · {case()}")
            passed += 1
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            print(f"FAIL {i} · {exc}", file=sys.stderr)
    print(f"{passed}/{len(tests)} offline examples passed")
    return 0 if passed == len(tests) else 1


if __name__ == "__main__":
    sys.exit(main())
