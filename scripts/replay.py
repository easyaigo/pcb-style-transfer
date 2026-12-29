#!/usr/bin/env python3
"""Re-evaluate recorded TwinQuartz CAD evidence without connecting to an editor."""
import argparse
import json
from pathlib import Path

from validation import validate_board, require

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    "wide": ("baseline", 36, 70.97602, False),
    "compact": ("style", 28, 63.40088, True),
    "custom": ("custom", 28, 63.40088, False),
}


def replay(name, folder=None):
    config, segments, length, challenge = CASES[name]
    logs = folder or ROOT / "examples" / "captured" / name
    params = json.loads((ROOT / "references" / (config+".json")).read_text(encoding="utf-8"))
    resolved = json.loads((logs / "profile.json").read_text(encoding="utf-8"))
    for key in ("style", "trackMil", "edgeMil", "splitGapMil"):
        require(params[key] == resolved[key], "profile differs: "+key)
    require(len(resolved["groups"]) == len(params["groups"]) == 2, "group count")
    for raw, final in zip(params["groups"], resolved["groups"]):
        require(all(final[k] == v for k,v in raw.items()), "channel assignments changed")
    summary = validate_board(logs, challenge)
    require([summary[k] for k in ("components","pins","nets","zones")] == [10,22,6,8], "board counts")
    require(summary["locked"] == ["J5","J6"], "unrecognized port roles")
    require(summary["segments"] == segments and abs(summary["signal_mm"]-length) < .00001, "route mismatch")
    if challenge:
        fault = json.loads((logs/"challenge.json").read_text(encoding="utf-8"))
        require(fault["expectedPair"] == ["IN_A","GND_A"], "wrong fault pair")
        require(any(g["name"] == "Clearance Error" for g in fault["observed"]["issues"]),
                "expected clearance issue not found")
    return summary


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("case", choices=[*CASES,"all"], nargs="?", default="all")
    cli.add_argument("--json", action="store_true")
    args=cli.parse_args()
    try:
        results = {name:replay(name) for name in (CASES if args.case=="all" else [args.case])}
    except (ValueError, TypeError, OSError, KeyError, IndexError) as e:
        cli.exit(1, "快照未通过复核 · "+str(e)+"\n")
    if args.json:
        print(json.dumps(results,ensure_ascii=False,indent=2))
    else:
        print("复核随库的嘉立创快照 · 不启动编辑器，不重新运行 ERC/DRC 或解析 Gerber")
        for name,r in results.items():
            print(f"PASS {name} · {r['segments']} 段 · {r['signal_mm']:.5f} mm · 8 块铜区 · 重开 ERC/DRC/飞线 0/0/0 · {r['fault_test']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
