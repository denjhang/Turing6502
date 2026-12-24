"""Rebuild R2 Inst16 response from two independent measured frequencies."""
import csv
import json
import math
from pathlib import Path

HERE=Path(__file__).resolve().parent
DATA=HERE.parent/'board'/'20261224-S11D-R2-242k-R5-10k'


def build():
    groups={}
    for run,hz in [('inst440',440),('inst440fix',440),('inst659',659)]:
        folder=DATA/run
        with (folder/'windows.csv').open() as f:
            windows=list(csv.DictReader(f))
        valid={r['name'] for r in windows if r['ok']=='1' and r['step']==r['read_step']}
        print(run,len(windows),'windows,',len(windows)-len(valid),'excluded')
        with (folder/'levels.csv').open() as f:
            rows=list(csv.DictReader(f))
        for w in {int(r['wave']) for r in rows}:
            values={}
            for r in rows:
                if int(r['wave'])!=w:continue
                v=int(r['code'])
                if (f'{w}-{hz}-{v}-{v}' not in valid or int(r['clips'])
                        or int(r['hz'])!=hz or v in values):
                    raise ValueError((run,w,v))
                values[v]=(float(r['left'])+float(r['right']))/2
            if set(values)==set(range(16)):
                if values[1]-values[0]<20:raise ValueError((run,w,'noise'))
                groups[w,hz]=(run,[values[v]-values[15] for v in range(1,16)])
    items=[]
    for w in range(16):
        (a,x),(b,y)=[groups[w,h] for h in (440,659)]
        spread=max(abs(l-r) for l,r in zip(x,y))
        db=[round((l+r)/2,5) for l,r in zip(x,y)]
        if spread>1 or not all(math.isfinite(v) for v in db) or max(db)>0:
            raise ValueError((w,spread,db))
        level=[0.]+[10**(v/20) for v in db]
        codes=[0]+[min(range(1,16),key=lambda j:abs(level[j]-level[1]-(1-level[1])*i/14))
                   for i in range(15)]
        print(w,round(spread,3),round(level[1]*100,2),codes)
        items.append(dict(wave=w,profile=DATA.name,runs=[a,b],max_delta_db=round(spread,5),
                          relative_db=[None]+db,codes=codes))
    return items


if __name__=='__main__':
    (HERE/'inst16-volume.json').write_text(json.dumps(build(),indent=2)+'\n',encoding='utf8')
