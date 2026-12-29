"""Fail-closed validation of TwinQuartz assembly snapshots (CAD coordinates in mil)."""
import hashlib
import json
import math
import re
from pathlib import Path

STACK = [1, 15, 16, 2]


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def load_profile(path):
    def unique(pairs):
        obj = {}
        for key, value in pairs:
            require(key not in obj, "重复配置键 " + key)
            obj[key] = value
        return obj
    cfg = json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    validate_profile(cfg, False)
    return cfg


def validate_profile(p, resolved=True):
    fields = {"style","edgeMil","splitGapMil","trackMil","groups"}
    require(isinstance(p, dict), "配置须为对象")
    require(set(p) == fields, "未知或缺失配置项 " + str(sorted(set(p) ^ fields)))
    require(type(p["style"]) is bool, "style must be boolean")
    for key, lo, hi in (("edgeMil", 20, 35), ("splitGapMil", 80, 120), ("trackMil", 10, 16)):
        require(type(p[key]) is int and lo <= p[key] <= hi, f"invalid {key}")
    require(isinstance(p["groups"],list) and len(p["groups"]) == 2, "expected two channels")
    refs = []
    for k, g in enumerate(p["groups"]):
        roles = {"port","crystal","bias","caps"}
        require(isinstance(g,dict) and {"domain","center"} <= g.keys()
                and not (g.keys() - roles - {"domain","center"}), "invalid channel fields")
        for role in roles & g.keys():
            vals = g[role] if role=="caps" else [g[role]]
            require(isinstance(vals,list) and len(vals)==(2 if role=="caps" else 1)
                    and all(isinstance(v,str) and re.fullmatch(r"[A-Z]+[0-9]+",v) for v in vals),
                    "invalid reference for "+role)
            refs.extend(vals)
        require(len(set(refs)) == len(refs), "ambiguous roles")
        require(g["domain"] == "AB"[k], "invalid roles")
        require(type(g["center"]) is int and abs(g["center"] - (400+800*k)) <= 20,
                "outside header corridor")
        if not resolved:
            continue
        require(roles <= g.keys(), "missing component roles")
    if not resolved:
        return
    require(len(set(refs)) == 10 and all(re.fullmatch(r"[A-Z]+[0-9]+", r) for r in refs),
            "ambiguous roles")


def norm(v):
    # CAD coordinates such as 339.99999999999994 re-open as 340.
    if type(v) is float:
        return round(v, 5)
    if isinstance(v, list):
        return [norm(x) for x in v]
    if isinstance(v, dict):
        return {k:norm(x) for k,x in v.items()}
    return v


def copper_shapes(p):
    e, d = p["edgeMil"], p["splitGapMil"]/2
    return sorted([[f"GND_{domain}", layer, {"polygon":["R", x, 1000-e, 800-d-e, 1000-2*e, 0, 0]}]
                   for domain, x in (("A", e), ("B", 800+d)) for layer in STACK])


def track_lengths(lines, width):
    result = {}
    for net, layer, x, y, u, v, w in lines:
        require(layer == 1 and w == width, "layer or width changed")
        dx, dy = abs(x-u), abs(y-v)
        require((dx or dy) and (not dx or not dy or dx == dy), "invalid 45-degree geometry")
        result[net] = result.get(net, 0) + math.hypot(dx, dy)*.0254
    require(set(result) == {"IN_A","OUT_A","IN_B","OUT_B"}, "unexpected routed net")
    return result


def validate_board(logs, challenge=False):
    def read(stage):
        record = norm(json.loads((logs/(stage+".json")).read_text(encoding="utf-8")))
        require(not record.get("error"), "failed stage "+stage)
        return record
    p = read("profile")
    validate_profile(p)
    src, prep, place, route, pour, before, after = map(
        read, ["source","prepare","place","route","pour","verify","recheck"])
    require(src["erc"] is True and src["issues"] == [] and after["erc"] is True
            and after["ercErrors"] == [], "incomplete schematic checks")
    require(before["saved"] is True and prep["count"] == 10, "missing save or import")
    require([prep["ratlines"], place["ratlines"], route["before"], route["after"],
             pour["ratlines"]] == [16,16,16,4,0], "unexpected ratline progression")
    require(pour["fills"] == 8 and pour["rebuilt"] == 8, "incomplete copper")
    for board in (before, after):
        require(board["drc"] is True and board["issues"] == [] and board["ratlines"] == 0,
                "unresolved DRC or connection")
        require(board["stack"] == STACK and sorted(board["layers"]) == sorted(STACK),
                "stack mismatch")
        require(board["layout"] == place["layout"] and board["nets"] == place["nets"]
                == prep["nets"], "component, lock or net changed")
        require(board["lines"] == route["lines"] and board["vias"] == route["vias"] == 0,
                "unexpected geometry or vias")
        from zone_review import review_zones
        margins = review_zones(p,board)
        require(board["filled"] == 8 and sorted(board["pours"]) == copper_shapes(p),
                "zone contour, layer, fill or net changed")
    parts = after["layout"]
    from pin_audit import audit_pins
    require(prep["groups"] == p["groups"], "roles differ from import")
    audit_pins(p, prep["layout"], prep["nets"], placed=False)
    audit_pins(p, parts, after["nets"])
    distances = {}
    for g in p["groups"]:
        port = parts[g["port"]]
        require(port["fixed"] is True and (port["x"],port["y"],port["angle"]) ==
                (g["center"],160,0), "header lock/position changed")
        for i, ref in enumerate(g["caps"]):
            _, net, x, y = parts[ref]["pins"][0]
            _, other, u, v = parts[g["crystal"]]["pins"][i]
            require(net == other == ("OUT_" if i else "IN_")+g["domain"], "capacitor mismatch")
            distances[net] = round(math.hypot(x-u,y-v)*.0254, 5)
    from trace_audit import audit_traces
    connectivity = audit_traces(parts, after["lines"])
    lengths = track_lengths(after["lines"], p["trackMil"])
    require(abs(sum(lengths.values()) - route["lengthMM"]) < 1e-4, "length mismatch")
    if challenge:
        test = read("challenge")
        require(test["observed"]["drc"] is False and test["observed"]["issues"] and
                test["removed"] is True and test["stable"] is True, "negative test inconclusive")
        for k in ("layout","nets","lines","pours","vias","ratlines","drc","issues","stack"):
            require(test["restored"][k] == before[k], "recovery mismatch "+k)
    return dict(zone_margins=margins, traces=connectivity, compact=p["style"], stack=after["stack"], components=len(parts),
                pins=sum(len(c["pins"]) for c in parts.values()), nets=len(after["nets"]),
                locked=[g["port"] for g in p["groups"]], ratlines=[16,4,0,after["ratlines"]],
                segments=len(after["lines"]), signal_mm=round(sum(lengths.values()), 5),
                each_net_mm={k:round(v,5) for k,v in lengths.items()},
                cap_to_crystal_pad_straight_mm=distances, vias=after["vias"],
                zones=len(after["pours"]), erc=len(after["ercErrors"]), drc=len(after["issues"]),
                unchanged_on_reopen=True, fault_test="detected_and_removed" if challenge else "off")


def check_output(run, challenge=False):
    import coppercheck
    result = validate_board(run/"data", challenge)
    hashes = json.loads((run/"data/input.json").read_text())
    for name, digest in hashes.items():
        out = run/"TwinQuartz"/name
        if name.endswith(".esch2") or name.endswith(".epcb2"):
            same = digest == hashlib.sha256(out.read_bytes()).hexdigest()
            require(same == name.endswith(".esch2"), "unexpected saved files")
    report = coppercheck.check(run/"Gerber.zip", board_path=run/"data/recheck.json")
    require(report["pass"] and report["probe_count"] == 22 and report["net_count"] == 6
            and report["ground_groups_ok"] and all(v == 2 for v in report["regions"].values()),
            "Gerber connectivity inconclusive or failed")
    result.update(verified_gerber=True, probes=report["probe_count"])
    return result, report


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    summary, copper = check_output(args.run, (args.run/"data/challenge.json").is_file())
    print(json.dumps(summary, indent=2))
