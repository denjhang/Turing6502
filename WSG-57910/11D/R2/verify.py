"""S11D R2 only. Check reopened editor exports before generating test ROMs."""
import csv
import hashlib
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "docs/s11a"))
import small_patch as spec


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
        raise RuntimeError("assertions required")
    project = read("project.json")
    assert len(project["schematics"]) == 2
    pins = {}
    for i, page in enumerate(project["schematics"], 1):
        sheet = f"0{i}"
        assert "S11D R2" in page["title"] and page["dataStr"] == read(sheet + "/sheet.json")
        seen = check(sheet)
        assert not (pins.keys() & seen.keys())
        pins.update(seen)
    assert pins == spec.pins, [(k,v,spec.pins.get(k)) for k,v in pins.items() if spec.pins.get(k)!=v]
    groups = defaultdict(list)
    for p,n in pins.items():
        if n != "NC":
            groups[n].append(p)
    assert min(map(len, groups.values())) >= 2
    print(len(groups), "merged nets", len(pins), "pins")
    (HERE/"pins.json").write_text(json.dumps(pins,indent=2)+"\n",encoding="utf8")
    with (HERE/"changes.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["端点","S11A","S11D R2","新网全部端点"])
        for k,n in spec.old.items():
            if pins[k]!=n:
                writer.writerow([k,n,pins[k]," ".join(groups[pins[k]])])
    netlist = "\n".join("(\n" + name + "\n" + "\n".join(sorted(pp)) + "\n)" for name,pp in sorted(groups.items()))
    (HERE/"nets.txt").write_text(netlist+"\n",encoding="ascii")
    native = HERE / "S11D_R2.net"
    if native.exists():
        rows = [g.split() for g in re.findall(r"\(\n([^)]*)\)",native.read_text(encoding="utf-8-sig"))]
        assert {n:sorted(pp) for n,*pp in rows} == {n:sorted(pp) for n,pp in groups.items()}
    return pins


def build():
    pins = verify()
    spec.pins.update(pins)
    import test_small_patch as model
    model.startup()
    model.test()
    folder = HERE/"ROM"
    folder.mkdir(exist_ok=True)
    sums = []
    with zipfile.ZipFile(HERE/"WSG_017_S11D_R2_TEST.zip","w",zipfile.ZIP_DEFLATED) as z:
        for u,fn in [(4,spec.wave),(6,spec.alu),(10,spec.main),(13,spec.ext)]:
            name = f"U{u}_S11D_R2_SST39SF040.bin"
            data = bytes(map(fn,range(524288)))
            (folder/name).write_bytes(data)
            sums.append(hashlib.sha256(data).hexdigest()+"  "+name)
            z.write(folder/name,name)
        (folder/"SHA256SUMS.txt").write_text("\n".join(sums)+"\n",encoding="ascii")
        z.write(folder/"SHA256SUMS.txt","SHA256SUMS.txt")
    with zipfile.ZipFile(HERE/"WSG_017_S11D_R2_TEST.zip") as z:
        assert z.testzip() is None
        for h,name in (s.split() for s in sums):
            assert hashlib.sha256(z.read(name)).hexdigest() == h
    print("ROM archive verified")


if __name__ == "__main__":
    build()
