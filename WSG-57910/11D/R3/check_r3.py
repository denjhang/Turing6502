"""Check the reopened R3 project against the six-voice study and R2 pins. No USB."""
import json
import re
import sys
from pathlib import Path
from collections import defaultdict

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'R2'))
import verify as r2
import six_voice as model

def check():
    if not __debug__:
        raise RuntimeError("Assertions required")
    r2.HERE = HERE
    project = r2.read("project.json")
    assert len(project["schematics"]) == 2
    allpins = {}
    for index, page in enumerate(project["schematics"], 1):
        sheet = f"{index:02}"
        assert page["title"] == ("01 S11D R3 6CH", "02 S11D R3 4066")[index-1]
        source = r2.read(sheet + "/sheet.json")
        assert page["dataStr"] == source
        frame = source["shape"][0]
        assert f"~{page['title']}~" in frame and f"~{index}/2~" in frame and "~3.0~" in frame
        group = r2.check(sheet)
        assert group.keys().isdisjoint(allpins)
        allpins.update(group)
    assert allpins == model.pins
    assert {p:n for p,n in allpins.items() if n != model.PINS[p]} == model.CHANGE
    nets = defaultdict(list)
    for p,n in allpins.items():
        if n != "NC":
            nets[n].append(p)
    nets = {n:sorted(pp) for n,pp in sorted(nets.items())}
    assert min(map(len, nets.values())) >= 2
    native = HERE / "S11D_R3.net"
    if native.exists():
        rows = [g.split() for g in re.findall(r"\(\n([^)]*)\)",native.read_text(encoding="utf-8-sig"))]
        assert {n:sorted(pp) for n,*pp in rows} == nets
        print("Native netlist matched")
    (HERE/"pins.json").write_text(json.dumps(allpins,indent=2)+"\n",encoding="utf8")
    (HERE/"nets.txt").write_text("".join("(\n"+n+"\n"+"\n".join(pp)+"\n)\n" for n,pp in nets.items()),encoding="ascii")
    print(len(nets), "merged nets", len(allpins), "pins")
    for n in ("STEP1","N1","N_GROUP","GROUP","RDATA"):
        print(n,*nets[n])

if __name__ == "__main__":
    check()
