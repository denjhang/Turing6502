"""Compare the same acquisition windows in 014 and 014A. No USB access."""
import csv
from pathlib import Path
from statistics import median
root=Path(__file__).resolve().parents[1]
def read(path):
    with path.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
a,b=read(root/'014基准.csv'),read(root/'记录/levels.csv')
with (root/'记录/AB.csv').open('w',newline='') as f:
    out=csv.writer(f)
    out.writerow('mode segment code WR VMID_L_dBFS GND_L_dBFS VMID_edge GND_edge'.split())
    for r in b:
        if r['mode']=='hold': continue
        keys='mode segment code WR'.split()
        old,=[v for v in a if all(v[k]==r[k] for k in keys)]
        out.writerow([*(r[k] for k in keys),old['L_dBFS'],r['L_dBFS'],old['edge_peak'],r['edge_peak']])
for data in [a,b]:
    p=[r for r in data if r['mode']=='pilot']
    print('pilot 255, fake 0, 128',*[r['L_dBFS'] for r in p[4:7]],'attenuation',float(p[6]['L_dBFS'])-float(p[4]['L_dBFS']))
    p=[r for r in data if r['mode']=='compare']
    print('near-full edges',sum(int(r['edge_peak'])>=32767 for r in p))
h=[r for r in b if r['mode']=='hold']
assert len(h)==18
for j in range(0,18,3):
    print(h[j]['code'],median(float(r['L_dBFS']) for r in h[j:j+3]))

