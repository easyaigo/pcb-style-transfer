"""Recompute the two real runs and compare only an isolated layout change."""
import argparse
import json
from pathlib import Path
from validation import check_output, require


def compare(wide, compact):
    def read(folder, key):
        return json.loads((folder/"data"/(key+".json")).read_text(encoding="utf-8"))
    for key in ["input", "client"]:
        require(read(wide, key)==read(compact, key), "different "+key)
    a,b = (read(folder,"profile") for folder in (wide,compact))
    require(a.pop("style") is False and b.pop("style") is True and a==b,
            "profiles must differ only in style")
    cases = []
    for folder in (wide,compact):
        case, _ = check_output(folder,(folder/"data/challenge.json").is_file())
        cases.append(case)
    before,after = cases
    saved = before["signal_mm"]-after["signal_mm"]
    return {"same_inputs":True,"comparison":"only capacitor placement is toggled",
            "wide":before,"compact":after,"saved_mm":round(saved,5),
            "saved_percent":round(100*saved/before["signal_mm"],2)}


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("wide",type=Path)
    cli.add_argument("compact",type=Path)
    args=cli.parse_args()
    print(json.dumps(compare(args.wide,args.compact),indent=2,ensure_ascii=False))
