"""014I. Sweep fixed U7 gain with the same quartet passage and calibration tone."""
import play as g
from pathlib import Path
import numpy as np, json, wave, sys, hashlib
root=g.root
fs=51800
def excerpt():
    idx=np.fromfile(next((next(root.parent.glob("014G-*"))/"记录").glob("1797835575285548100/index.bin")),np.uint8)
    assert idx.size==118*fs*4
    x=g.b.SINE[idx].reshape(-1,4).astype(float)-128
    active=np.sum((x.reshape(-1,fs//10,4)**2).mean(axis=1)>.22,axis=1)
    pwr=(x.mean(axis=1).reshape(-1,fs//10)**2).mean(axis=1)
    j=np.argmax(pwr*(active==4))
    assert active[j]==4
    k=max(0,min(j-8,1160))
    print('quartet',k/10,'to',k/10+2,'max window',j/10,flush=True)
    music=x[k*(fs//10):(k+20)*(fs//10)].ravel()
    t=np.arange(fs*4)/(fs*4)
    a=2.50*np.sin(2*np.pi*773*t)
    a*=np.clip(np.minimum(t,1-t)*40,0,1)
    tone=np.diff(np.rint(np.cumsum(a)),prepend=0)
    n=int(fs*4*.015)
    music[:n]*=np.linspace(0,1,n)
    music[-n:]*=np.linspace(1,0,n)
    lut=np.array([np.flatnonzero(g.b.SINE==c)[0] for c in range(125,132)],np.uint8)
    return lut[np.concatenate([tone,music]).round().astype(int)+3]
def inspect(p):
    meta=json.loads((p/'log.json').read_text())
    log=meta['log']
    times,rec=np.loadtxt(p/'capture.csv',delimiter=',').T
    with wave.open(str(p/'capture.wav')) as w:
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)/32768
    def db(x):return round(float(20*np.log10(max(1e-9,x))),2)
    a,b=np.interp([log[0]['t'],log[0]['u']],times,rec)
    y=x[round(48000*(a+.10)):round(48000*(b-.10)),0]
    z=abs(np.fft.rfft(y*np.hanning(len(y)),48000))*4/len(y)
    f=675+int(z[675:850].argmax())
    def amp(f):return np.linalg.norm(z[f-14:f+15])/np.sqrt(1.5*48000/len(y))
    harm=np.linalg.norm([amp(f*i) for i in range(2,6)])
    music=x[round(48000*np.interp(log[1]['t'],times,rec)):round(48000*np.interp(log[-1]['u'],times,rec))]
    r=dict(batch=p.name,level=meta['level'],peak=db(abs(x).max()),clip=int((abs(x)>=32767/32768).sum()),toneHz=f,fund=db(amp(f)),h2_5_dBc=db(harm/amp(f)),musicPeak=db(abs(music).max()),gap=round(times[-1]-rec[-1],3),restore=(p/'restore.txt').read_text())
    (p/'levels.json').write_text(json.dumps(r,indent=2))
    print(r,flush=True)
    return r
if __name__=='__main__':
    idx=excerpt()
    packets=[(a.tobytes(),g.b.LUT[a].tobytes()+b'\x87') for a in np.split(idx,3)]
    g.b.stream=g.stream
    for level in map(int,sys.argv[1:]):
        assert level in range(1,256)
        p=g.b.play('level-test',(fs,packets,level))
        r=inspect(p)
        if r['peak']>-3 or r['clip']:break

