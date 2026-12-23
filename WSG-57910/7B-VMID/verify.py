"""Read-only check of the saved S7B project and exported Protel netlist."""
import json
from pathlib import Path
import re
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
from core import pins


def read(name):
    return json.loads((here / name).read_text(encoding="utf-8-sig"))


project = read("native.json")
assert project["title"] == "WSG Phase R2R 015D"
sheet, = project["schematics"]
assert sheet["dataStr"] == read("01/sheet.json")
parts = {ref: line["name"] for line in read("01/bom.json")["lines"]
         for ref in line["designators"]}
assert parts["R6"] == parts["R12"] == "10k"
assert parts["C1"] == "1u" and parts["C5"] == "100n"
assert parts["U9.1"] == parts["U9.2"] == parts["U8.1"] == "MCP6002-E/SN"
expected = pins(7)
expected.update({
    "R6-2": "+5V", "R6-1": "VHALF", "R12-2": "GND", "R12-1": "VHALF",
    "C1-1": "GND", "C1-2": "VHALF", "C5-1": "GND", "C5-2": "+5V",
    "U9-3": "VHALF", "U9-2": "VMID", "U9-1": "VMID", "U9-4": "GND",
    "U9-8": "+5V", "U9-5": "VMID", "U9-6": "SPARE", "U9-7": "SPARE",
})
assert expected == read("pins.json")
actual = {}
raw = (here / "native.net").read_text(encoding="utf-8-sig")
for block in re.findall(r"\(\n([^)]*)\)", raw):
    name, *members = block.split()
    for pin in members:
        assert pin not in actual, pin
        actual[pin] = name
wired = {p: k for p, k in expected.items() if k != "NC"}
assert actual == wired, actual.items() ^ wired.items()
print(f"S7B OK: {len(actual)} connected, {len(expected)-len(actual)} NC, "
      f"{len(set(actual.values()))} nets. Native JSON matches reopened sheet.")
