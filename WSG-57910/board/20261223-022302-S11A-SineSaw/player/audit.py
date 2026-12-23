import csv,json,statistics,sys
from pathlib import Path
p=Path(__file__).resolve().parents[1]
if len(sys.argv)>1:p=p.parent/sys.argv[1]
rows=list(csv.DictReader((p/'events.csv').open()))
cfg=json.loads((p/'envelope.json').read_text())
sine=cfg['sine']==15
order=[(0,15),*((2,c) for c in cfg['saw'])] if sine else [(2,15),*((0,c) for c in cfg['sine'])]
last=[None]*4
counts=[0]*6
poly=0
for r in rows:
    poly=max(poly,sum(int(r[f'v{i}'])>0 for i in range(4)))
    for i in range(4):
        key=int(r[f'w{i}']),int(r[f'v{i}'])
        if int(r['attacks'])&(1<<i):
            assert key==order[0]
            counts[0]+=1
        elif key[1] and key!=last[i]:
            n=order.index(key)
            assert n>0 and last[i]==order[n-1]
            counts[n]+=1
        last[i]=key
assert counts[0]==740 and all(k[1]==0 for k in last)
times=sorted(float(r['update_ms']) for r in rows)
o=dict(commands=len(rows),max_voices=poly,stages=order,entries=counts,median_ms=statistics.median(times),p95_ms=times[int(len(times)*.95)],max_ms=max(times),slow=sum(x>1000/60 for x in times))
print(o)
(p/'audit.json').write_text(json.dumps(o,indent=2))
