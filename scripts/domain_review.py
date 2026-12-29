"""Review a six-channel isolation summary. No Gerber parsing or hardware tests."""
import argparse
import json
from pathlib import Path

FIXTURE = Path(__file__).resolve().parents[1] / "examples/domains/six.json"
# Counts belong to this particular design. Do not infer them from observations.
EXPECTED = {f"{rail}_{i}": n for i in range(1, 7)
            for rail, n in (("B12", 5), ("BGND", 8))}
CODES = {"pass": 0, "blocked": 1, "incomplete": 2}


def unique_keys(pairs):
    """A duplicate JSON key must not overwrite a previously reported fault."""
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"重复字段 {k}")
        out[k] = v
    return out


def review(data, demo_bridge=False, common_pins=None):
    """Keep missing evidence separate from confirmed failures on other nets."""
    expected = dict(EXPECTED)
    if common_pins is not None:
        if type(common_pins) is not int or common_pins < 1:
            raise ValueError("公共地预期脚数须为正整数")
        expected["GND"] = common_pins
    missing, faults = [], []
    domains = data.get("domains") if isinstance(data, dict) else None
    if not isinstance(domains, dict):
        domains = {}
    for net in sorted(set(domains) - expected.keys()):
        missing.append(f"预期清单外的网络 {net}，请核对输入范围")
    for net, pins in expected.items():
        row = domains.get(net)
        if not isinstance(row, dict):
            missing.append(f"{net} 缺少网络记录")
            continue
        for key, wanted, label in (("pins", pins, "引脚"), ("copper_groups", 1, "连通组")):
            value = row.get(key)
            if type(value) is not int or value < 0:
                missing.append(f"{net} 缺少有效的{label}数")
            elif value != wanted:
                faults.append(f"{net} {label}数 {value}，预期 {wanted}")
        others = row.get("other_net_names")
        if not isinstance(others, list):
            missing.append(f"{net} 缺少跨网接触清单")
            continue
        for peer in others:
            if not isinstance(peer, str) or not peer.strip() or peer == net:
                missing.append(f"{net} 的跨网清单含无效网名")
            else:
                faults.append(f"{net} 接触 {peer}")
    status = "blocked" if faults else ("incomplete" if missing else "pass")
    if demo_bridge and status == "pass":
        # Copy both rows so the caller can reuse the exact baseline.
        altered = dict(domains)
        a, b = "BGND_1", "BGND_2"
        for net, peer in ((a, b), (b, a)):
            altered[net] = dict(domains[net], other_net_names=[peer])
        return dict(review(dict(data, domains=altered), common_pins=common_pins), injected=True)
    return dict(status=status, faults=faults, missing=missing, injected=False,
                expected=len(expected), present=len(expected.keys() & domains.keys()),
                bench_verified=False)


def main():
    parser = argparse.ArgumentParser(description="离线复查六路供电与浮地的连通摘要")
    parser.add_argument("file", type=Path, nargs="?", default=FIXTURE)
    parser.add_argument("--demo-bridge", action="store_true",
                        help="仅在通过的摘要副本中模拟两路浮地接触，不改文件")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--common-pins", type=int, help="一并核查公共地，填入独立网表给出的预期引脚数")
    args = parser.parse_args()
    try:
        data = json.loads(args.file.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
        report = review(data, args.demo_bridge, args.common_pins)
    except (OSError, ValueError) as exc:
        report = dict(status="incomplete", faults=[], missing=[str(exc)], injected=False,
                      expected=len(EXPECTED)+int(args.common_pins is not None), present=0, bench_verified=False)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        label = "合成样例" if args.file.resolve() == FIXTURE else "输入摘要"
        mode = " · 内存模拟铜桥" if report["injected"] else ""
        outcome = {"pass": "摘要通过", "blocked": "拦截", "incomplete": "证据不足"}
        print(f"{label}{mode} · 六路独立供电和浮地 · {report['present']}/{report['expected']} 网")
        print("预期每路 B12 有 5 脚、BGND 有 8 脚，各自连通且无混网")
        for reason in report["faults"] + report["missing"]:
            print("  " + reason)
        print(f"{outcome[report['status']]} · 仅核对摘要，未复算铜图或实测")
    return CODES[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
