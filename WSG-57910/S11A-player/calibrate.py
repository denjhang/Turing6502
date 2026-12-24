"""Build the S11A inverse gain curves from raw hardware sweep measurements."""
import csv
import json
import math
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'board' / '20261224-S11A-160k'

def rows(*runs):
    for run in runs:
        with (DATA/run/'probe'/'levels.csv').open(encoding='utf8') as f:
            for r in csv.DictReader(f):
                if int(r['clips']):
                    raise ValueError(f'Clipped data in {run}')
                yield (int(r['wave']),int(r['hz']),int(r['target']),int(r['code']),
                       mean([float(r['left']),float(r['right'])]))

def build():
    curve = {}
    for w,fr,i,code,db in rows('up440','extra440','down659'):
        if code!=i or (w,fr,i) in curve or not math.isfinite(db):
            raise ValueError(f'Invalid raw measurement {w}, {fr}, {i}')
        curve[w,fr,i]=db
    if set(curve)!={(w,f,i) for w in range(8) for f in (440,659) for i in range(16)}:
        raise ValueError('Expected two complete per-wave sweeps')
    result=[]
    for w in range(8):
        if any(curve[w,f,1]-curve[w,f,0]<=20 for f in (440,659)):
            raise ValueError(f'Wave {w} has insufficient separation from mute')
        relative=[mean(curve[w,f,i]-curve[w,f,15] for f in (440,659)) for i in range(1,16)]
        if any(abs((curve[w,440,i]-curve[w,440,15])-(curve[w,659,i]-curve[w,659,15]))>=1 for i in range(1,16)):
            raise ValueError(f'Wave {w} responses disagree across frequencies')
        # Target uniform amplitude between the lowest audible level and full scale.
        gain=[0]+[10**(db/20) for db in relative]
        desired=[0]+[gain[1]+(1-gain[1])*(i-1)/14 for i in range(1,16)]
        # Ignore a reversed step at binary carries (notably 7 -> 8).
        usable=[1]
        for j in range(2,15):
            if gain[usable[-1]] < gain[j] < gain[15]:
                usable.append(j)
        usable.append(15)
        table=[0]+[min(usable,key=lambda j:abs(gain[j]-desired[i])) for i in range(1,15)]+[15]
        if table!=sorted(table):
            raise ValueError(f'Non-monotonic mapping for wave {w}')
        result.append(dict(wave=w,profile=DATA.name,relative_db=[None]+[round(x,4) for x in relative],
                           target_db=[None]+[round(20*math.log10(x),4) for x in desired[1:]],codes=table))
        print(w,table)
    return result

if __name__=='__main__':
    result=build()
    (HERE/'volume.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
