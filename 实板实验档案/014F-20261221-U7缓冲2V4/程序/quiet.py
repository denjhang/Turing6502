"""Offline only. Split out quiet segments without normalization, verify U7 update counts."""
import csv, wave
import numpy as np
import transient as tr
import dwell

root = tr.root
fs = 48000
def clip(x, a, b):
    y = x[round(a*fs):round(b*fs)]
    assert len(y)>2*240
    y = y.copy()
    y[:240] *= np.linspace(0,1,240)[:,None]
    y[-240:] *= np.linspace(1,0,240)[:,None]
    return y

def save(name, parts):
    gap = np.zeros((int(.24*fs),2))
    with wave.open(str(root/(name+'.wav')), 'wb') as w:
        w.setparams((2,2,fs,0,'NONE','not compressed'))
        w.writeframes((np.concatenate([s for p in parts for s in (p,gap)])*32768).astype('<i2').tobytes())

def one(mode):
    return next(p for p in sorted((root/'记录').iterdir())
                if (p/'mode.txt').read_text()==mode and (p/'log.json').exists()
                and any(r['id']==p.name and r['valid']=='True' for r in runs))

with (root/'批次.csv').open(encoding='utf-8-sig') as f:
    runs = list(csv.DictReader(f))
with (root/'频段.csv').open(encoding='utf-8-sig') as f:
    recs = list(csv.DictReader(f))

for mode in ('curved','shared','balanced','match','small'):
    for rid in dict.fromkeys(r['id'] for r in recs if r['mode']==mode):
        for window in ('all','tail'):
            d=[r for r in recs if r['id']==rid and r['window']==window]
            if not d:continue
            m=[round(float(np.median([float(r[k]) for r in d])),2) for k in ('combined','high_P99','high_median','avg_per_voice')]
            print(mode,rid,window,*m,sum(int(r['events']) for r in d))
for mode in ('match','small'):
    x,l=tr.load(one(mode))
    save('弱音-'+mode,[clip(x,r['t']+.05,r['u']-.05) for r in l[1:-1]])
pair=[]
for mode in ('curved','shared'):
    x,l=tr.load(one(mode))
    pair.append([clip(x,r['t']+.62*(r['u']-r['t']),r['u']-.05) for r in l[1:-1]])
save('尾音AB',[s for pair in zip(*pair) for s in pair])

import json
groups={}
for r in runs:
    if r['mode'] in ('fall24','rise24') and r['valid']=='True':
        a=json.loads((root/'记录'/r['id']/'metrics.json').read_text())
        groups[r['mode']]={d['v']:d['tone'][0] for d in a[1:-1]}
with (root/'增益.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f)
    w.writerow(['code','fall_dBFS','rise_dBFS','mean_dBFS','relative_to_192_dB'])
    avg=lambda v:np.mean([d[v] for d in groups.values()])
    for v in sorted(groups['fall24'],reverse=True):
        w.writerow([v,groups['fall24'][v],groups['rise24'][v],round(avg(v),2),round(avg(v)-avg(192),2)])
