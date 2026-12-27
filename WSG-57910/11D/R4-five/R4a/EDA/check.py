"""Verify the two reopened EasyEDA Standard sheets against the R4a pin list."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent

def read(path):
    return json.loads((HERE / path).read_text(encoding="utf-8-sig"))


def check(sheet):
    shapes = read(sheet + "/sheet.json")["shape"]
    actual = {}
    pins = {}
    degree = Counter()
    nc, nodes = set(), []
    for line in shapes:
        a = line.split("~")
        if a[0] == "LIB" and "frame_lib_" not in line:
            parts = line.split("#@$")
            ref = next(x.split("~")[12] for x in parts if x.startswith("T~P~")).split(".")[0]
            for pin in (x for x in parts if x.startswith("P~")):
                xy = tuple(map(float, pin.split("~")[4:6]))
                assert xy not in pins
                pins[xy] = ref + "-" + pin.split("^^")[4].split("~")[4]
                degree[xy] += 1
        if a[0] in ("J", "O"):
            xy = tuple(map(float, a[1:3]))
            if a[0] == "J":
                nodes.append(xy)
            else:
                assert xy not in nc and a[5] == "#33cc33" and a[4].count("M") == 2
                nc.add(xy)
        if a[0] == "F":
            degree[tuple(map(float, a[2:4]))] += 1
        if a[0] == "W":
            c = list(map(float, a[1].split()))
            degree[tuple(c[:2])] += 1
            degree[tuple(c[-2:])] += 1
    assert Counter(nodes) == Counter([xy for xy, n in degree.items() if n >= 3]), nodes
    assert all(degree[x] == 1 and x in pins for x in nc)
    for net in read(sheet + "/nets.json")["nets"]:
        for pin in net["pins"]:
            key = pin["designator"].split(".")[0] + "-" + pin["pinNumber"]
            assert key not in actual
            actual[key] = net.get("name", "NC")
    assert set(actual) == set(pins.values())
    assert {p for p,n in actual.items() if n=="NC"} == {pins[x] for x in nc}
    print(sheet, len(actual), "pins,", len(nc), "NC,", len(nodes), "junctions")
    return actual


def verify():
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    project = read("project.json")
    assert project["title"] == "WSG 018 S11D R4a 5CH 4MHz"
    pages = project["schematics"]
    assert [p["title"] for p in pages] == ["01 S11D R4a 5CH","02 S11D R4a 4066"]
    expected_ids = ["c887b6afcd0c45dbb2d498b203a478e1", "12989a79210342aa946267dd52b15726"]
    pins = {}
    for number, page in enumerate(pages, 1):
        folder = f"{number:02}"
        sheet = read(folder + "/sheet.json")
        assert sheet == page["dataStr"]
        assert sheet["head"]["uuid"] == expected_ids[number - 1]
        frame = sheet["shape"][0]
        assert "~" + page["title"] + "~" in frame and "~R4a~" in frame
        assert f"~{number}/2~" in frame
        notes = " ".join(t.split("~")[12] for t in sheet["shape"] if t.startswith("T~"))
        assert "五声部" in notes and "六声部" not in notes and "6CH" not in notes
        if number == 1:
            assert all(t in notes for t in ("210 拍", "19.048", "U4-30", "DQ7", "GROUP", "W=8"))
        seen = check(folder)
        assert pins.keys().isdisjoint(seen)
        pins.update(seen)
    target = read("../pins.json")
    assert len(pins) == 348 and pins == target, pins.items() ^ target.items()
    nets = defaultdict(list)
    for pin, name in pins.items():
        if name != "NC":
            nets[name].append(pin)
    assert len(nets) == 90 and min(map(len, nets.values())) >= 2
    assert set(nets["GROUP"]) == {"U12-19", "U10-1", "U2-1"}
    assert set(nets["DQ7"]) == {"U2-19", "U3-18", "U6-21", "U4-30"}
    nets = {n: sorted(pp) for n, pp in sorted(nets.items())}
    netlist = "".join("(\n" + n + "\n" + "\n".join(pp) + "\n)\n" for n, pp in nets.items())
    if (HERE.parent / "candidate.net").exists():
        assert (HERE.parent / "candidate.net").read_text(encoding="ascii") == netlist
    (HERE / "derived.net").write_bytes(netlist.encode("ascii"))
    native = HERE / "native.net"
    if native.exists():
        rows = [g.split() for g in re.findall(r"\(\n([^)]+)\)", native.read_text(encoding="utf-8-sig"))]
        assert {n: sorted(pp) for n, *pp in rows} == nets
        print("Native Protel nets matched")
    print("R4a: 348 pins, 90 merged nets matched, U4-30 on DQ7")


if __name__ == "__main__":
    verify()
