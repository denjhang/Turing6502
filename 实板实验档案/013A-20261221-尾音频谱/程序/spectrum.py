import numpy as np
from tail import ROOT,SINE,RATE,rows,audio,json
from pathlib import Path

def bands(y,fs,freq):
    y=y-y.mean()
    w=np.hanning(len(y))
    z=abs(np.fft.rfft(y*w))**2*2/(len(y)*np.sum(w*w))
    f=np.fft.rfftfreq(len(y),1/fs)
    masks=[np.min(abs(f[:,None]-np.array(freq)),axis=1)<16]+[(f>=lo)&(f<hi) for lo,hi in [(500,2000),(2000,5000),(5000,10000),(10000,18000)]]
    return np.array([10*np.log10(z[m].sum()+1e-25) for m in masks])
def analyse(p,old=False):
    log=json.loads((p/'log.json').read_text())
    mode='density' if old else (p/'mode.txt').read_text()
    print(p.name,mode,(p/'restore.txt').read_text())
    total=0
    expected=None if old else rows(mode)
    for j,r in enumerate(log):
        a=(p/f'{j}.addr').read_bytes()
        b=(p/f'{j}.read').read_bytes()
        if len(a)!=r['n'] or b[::2]!=a or b[1::2]!=a:raise IOError(j)
        if not old and expected[j][1]!=a:raise IOError('reconstruct')
        total+=len(a)
    print('matched',total*2)
    try:x,log=audio(p)
    except IOError as e:print('excluded',e);return
    for j,r in enumerate(log):
        a=(p/f'{j}.addr').read_bytes()
        dac=SINE[np.frombuffer(a,np.uint8)]
        for t in ([.06,.91] if mode!='levels' else [.28]):
            y=x[round(48000*(r['t']+t)):][:8640,0]/32768
            digital=dac[round(t*RATE):round((t+.18)*RATE)]
            v=bands(y,48000,r['notes'])
            q=bands(digital,RATE,r['notes'])
            print(r['label'],t,'dBFS',*v.round(1),'relative',*(v[1:]-v[0]).round(1),'digital relative',*(q[1:]-q[0]).round(1))
if __name__=='__main__':
    old=ROOT/'对照'
    if old.exists():analyse(old,True)
    for p in sorted((ROOT/'记录').glob('*/log.json')):analyse(p.parent)
