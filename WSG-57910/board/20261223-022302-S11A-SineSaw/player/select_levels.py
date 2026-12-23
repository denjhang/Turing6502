import csv,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
t=list(csv.DictReader((root/'volume.csv').open()))
ref=float(t[15]['sine_rel_dB'])
def db(c):return round(float(t[c]['saw_rel_dB'])-ref,2)
codes=[min(range(1,16),key=lambda c:abs(db(c)-target)) for target in [-1.6,-3.3,-5.5,-9,-14]]
assert len(set(codes))==5 and all(db(x)>db(y) for x,y in zip(codes,codes[1:])) and db(codes[0])<0
(root/'envelope.json').write_text(json.dumps(dict(sine=15,saw=codes,db=[db(c) for c in codes]),indent=2))
