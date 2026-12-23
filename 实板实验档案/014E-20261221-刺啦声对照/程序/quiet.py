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
pairs = []
for mode, p in [('song',root/'014D'/'song'), ('piano',one('piano'))]:
    x, log = tr.load(p)
    tails = []
    for i,r in enumerate(log[1:-1],1):
        tails.append(clip(x,r['t']+.62*(r['u']-r['t']),r['u']-.05))
        if mode=='piano':
            cmd,a,v = dwell.build(r['row'])
            assert (p/f'{i}.gain').read_bytes()==v.tobytes()
            assert (p/f'{i}.addr').read_bytes()==a.tobytes()
            frames=np.frombuffer(cmd,np.uint8).reshape(-1,258)
            off=3*(28+20)+4+56
            mask=np.any(frames[:,off:off+30]!=np.frombuffer(dwell.c.D(232)*10,np.uint8),axis=1)
            assert np.array_equal(np.flatnonzero(mask), np.flatnonzero(np.diff(v[::3]))+1)
            assert np.array_equal(frames[mask,off+1],v[::3][mask])
            print('U7 writes',i,mask.sum(),'for',len(a),'wave points')
    pairs.append(tails)
    for part in ('all','tail'):
        rows = [r for r in recs if r['mode']==mode and r['window']==part]
        print(mode,part,'high P99 relative to tones',np.round(np.median(
            [float(r['high_P99'])-float(r['combined']) for r in rows]),2))
save('尾音AB',[s for pair in zip(*pairs) for s in pair])
x,l=tr.load(one('soft'))
save('弱音对照',[clip(x,r['t']+.05,r['u']-.05) for r in l[1:-1]])

