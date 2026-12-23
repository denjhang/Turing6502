"""Generate a continuity plan. Physical hole availability is not inferred."""
import json,csv
from build import BASE as b
old=json.loads((b.parent/'9C/pins.json').read_text())
new=json.loads((b/'pins.json').read_text())
rows=[]
def link(a,c):
    assert new[a]==new[c] and new[c]!='NC',(a,c)
    rows.append((len(rows)+1,new[c],a,c))
def pair(x,y,l,r):
    assert len(l)==len(r)
    for p,q in zip(l,r):link(f'U{x}-{p}',f'U{y}-{q}')
pair(13,12,[13,14,15,17,18,19,20],[3,4,7,8,13,14,17])
pair(12,13,[2,5,6,9,12,15,16],[25,4,27,26,28,29,3])
pair(12,10,[2,5,12,15,16],[29,3,2,30,1])
pair(13,2,[25,4],[7,6])
pair(13,4,[26],[25])
pair(12,6,[6],[25])
pair(3,4,[13,14,17],[27,26,23])
pair(6,13,list(range(12,4,-1)),list(range(12,4,-1)))
pair(10,13,[5,8,28],[23,2,30])
pair(1,13,[10],[1])
link('X1-8','U12-11')
for p,v in new.items():
    if p not in old and v in ['GND','+5V']:
        rows.append((len(rows)+1,v,'电源轨',p))
# Include old nets (after the twelve cuts). All required endpoints must be connected.
parent={k:k for k in new}
def find(p):
    while p!=parent[p]:p=parent[p]
    return p
def join(p,q):
    assert new[p]==new[q]
    assert find(p)!=find(q)
    parent[find(p)]=find(q)
cuts={p for p,n in old.items() if n=='GND' and new[p]!=n}
root={}
for p,v in old.items():
    if v=='NC' or p in cuts:continue
    if new[p] in root:join(root[new[p]],p)
    else:root[new[p]]=p
for _,v,p,q in rows:join(root[v] if p=='电源轨' else p,q)
assert len({find(p) for p,v in new.items() if v!='NC'})==len(set(new.values()))-1
with (b/'wires.csv').open('w',encoding='utf-8-sig',newline='') as f:
    out=csv.writer(f)
    out.writerow(['序号','网络','起点示例','终点'])
    out.writerows(rows)
print('GND cuts',len(cuts),'signal links',sum(r[2]!='电源轨' for r in rows),'power links',sum(r[2]=='电源轨' for r in rows),'all nets reconstructed')

