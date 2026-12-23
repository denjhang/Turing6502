from pathlib import Path
import numpy as np,json,wave,hashlib,csv
from bands import peaks
root=Path(__file__).resolve().parents[1]
if '--015B' in __import__('sys').argv:
    root=root/'015B'
def db(p):return round(float(10*np.log10(max(1e-15,p))),2)
def audit(p):
    key=(p/'mode.txt').read_text().strip()
    t,r=np.loadtxt(p/'capture.csv',delimiter=',').T
    lag=max(t-r)
    log=json.loads((p/'log.json').read_text())
    ph=np.fromfile(p/'phase.bin','u1')
    g=np.fromfile(p/'gain.bin','u1')
    assert len(g)==len(ph)==168000*len(log)
    for v,a in zip(log,np.split(ph,len(log))):
        assert hashlib.sha256(np.repeat(a,2).tobytes()).hexdigest()==v['sha']
    before,after=(p/'restore.txt').read_text().split(' -> ')
    assert int(before,16)==int(after,16)
    with wave.open(str(p/'capture.wav')) as w:
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)/32768
    a,b=np.interp([log[0]['t']+.12,log[-1]['u']-.12],t,r)
    y=x[round(a*48000):round(b*48000)]
    clip=np.sum((y>=32767/32768)|(y<=-1))
    rec=dict(key=key,batch=p.name,gap=round(float(lag),3),clip=int(clip),valid=int(lag<.14 and clip==0),bytes=len(ph)*2,changes=int(np.count_nonzero(np.diff(g))),hz=round(len(ph)/(log[-1]['u']-log[0]['t'])))
    if len(y)>4000:
        z=np.lib.stride_tricks.sliding_window_view(y[:,0],192)[::48]
        pow=abs(np.fft.rfft(z*np.hanning(192),axis=1))**2*2/(192*np.sum(np.hanning(192)**2))
        high=pow[:,24:73].sum(1)
        med=np.median(np.lib.stride_tricks.sliding_window_view(np.pad(high,12,mode='edge'),25),axis=1)
        hits=np.flatnonzero((high>10*med)&(high>10**-5.2))
        rec.update(hits=int(bool(len(hits))+np.sum(np.diff(hits)>6)),hi99=db(np.percentile(high,99)),hi50=db(np.median(high)),music=db(np.mean(pow[:,1:20].sum(1))),peak=db(np.max(y*y)))
    if len(y)>=4800:
        rec['band330'],rec['band494'],rec['delta']=peaks(y*32768)
    if key.endswith('scale') or '-probe' in key:
        for j in range(8):
            start,end=log[0]['t'],log[-1]['u']
            l,h=np.rint(np.interp(start+(end-start)*(j+np.array([.22,.78]))/8,t,r)*48000).astype(int)
            if h-l>=4800:
                rec['step'+str(j)]=peaks(x[l:h]*32768)[0]
    return rec
rows=[audit(p) for p in sorted((root/'记录').iterdir()) if (p/'restore.txt').is_file() and (p/'log.json').is_file()]
with (root/'results.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for v in rows for k in v)));w.writeheader();w.writerows(rows)
for row in rows:print(*row.values())

