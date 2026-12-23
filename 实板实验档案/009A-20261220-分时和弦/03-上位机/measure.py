"""Offline reproduction of 009A measurements. No hardware access."""
import json,wave,csv
import numpy as np
from chord import OUT,F,make,groups

def measure(p):
    log=json.loads((p/'log.json').read_text())
    group=p.name.split('-')[0]
    assert [l['name'] for l in log]==groups[group]
    with wave.open(str(p/'capture.wav')) as w:
        assert w.getparams()[:3]==(2,2,48000)
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    n=sum(2*l['n'] for l in log)
    for i,l in enumerate(log):
        a=(p/f'{i}.addr').read_bytes()
        r=(p/f'{i}.read').read_bytes()
        assert l['on'] and len(a)==l['n'] and make(l['name'])==a==r[::2]==r[1::2]
    clip=int((abs(x)>=32767).sum())
    print(p.name,'bytes',n,'clip',clip,'duration',len(x)/48000,'end',round(log[-1]['u'],2))
    if len(x)/48000<log[-1]['u'] or clip:
        print('rejected');return n
    # 96 ms windows every 24 ms: don't require continuous phase across USB stalls.
    size=4608
    t=np.arange(size)/48000
    window=np.hanning(size)
    proj=np.exp(-2j*np.pi*F[:,None]*t)*window*2/window.sum()
    hz=np.fft.rfftfreq(131072,1/48000)
    rows=[]
    for i,l in enumerate(log):
        y=x[round((l['t']+.12)*48000):round((l['u']-.10)*48000)]
        blocks=np.lib.stride_tricks.sliding_window_view(y,size,axis=0)[::1152]
        amp=abs((blocks-blocks.mean(axis=-1,keepdims=True))@proj.T)
        med=np.median(amp,axis=0)
        z=abs(np.fft.rfft((y-y.mean(axis=0))*np.hanning(len(y))[:,None],131072,axis=0))*4/len(y)
        for c,ch in enumerate('LR'):
            row=dict(index=i,slots=l['name'],channel=ch,windows=len(amp))
            for j,k in enumerate('CEG'):
                peak=np.argmax(z[:,c]*(abs(hz-F[j])<6))
                row[k+'_Hz']=round(hz[peak],3)
                row[k]=med[c,j]
                row[k+'_p10']=np.percentile(amp[:,c,j],10)
                row[k+'_p90']=np.percentile(amp[:,c,j],90)
            spur=np.argmax(z[:,c]*(hz>800)*(hz<10000))
            row['other_Hz']=hz[spur]
            row['other_amp']=z[spur,c]
            row['other_dBc']=20*np.log10(z[spur,c]/max(1,max(z[abs(hz-f)<6,c].max() for f in F)))
            rows.append(row)
    for ch in 'LR':
        b=[r for r in rows if r['channel']==ch]
        v=np.array([[r[k] for k in 'CEG'] for r in b])
        ref=np.mean(v[[r['slots']=='222' for r in b]],axis=0)
        db=20*np.log10(v/ref)
        for i,r in enumerate(b):
            for j,k in enumerate('CEG'):
                r[k+'_dB']=round(db[i,j],3)
            if ch=='L':print(r['slots'],v[i].round(),db[i].round(2),'spur',round(r['other_Hz']),round(r['other_dBc'],1))
    with (p/'metrics.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    # Separate listening copy. Same gain for every segment, no equalization per note.
    n0=np.arange(-480,481)
    kernel=2*700/48000*np.sinc(2*700/48000*n0)*np.hanning(len(n0))
    kernel/=kernel.sum()
    lp=np.column_stack([np.convolve(x[:,i],kernel,'same') for i in range(2)])
    assert np.max(abs(lp))<32767
    with wave.open(str(p/'listen-700Hz.wav'),'wb') as w:
        w.setparams((2,2,48000,0,'NONE','not compressed'))
        w.writeframes(np.rint(lp).astype('<i2').tobytes())
    return n

if __name__=='__main__':
    if not __debug__:raise RuntimeError('run without -O')
    print('read bytes',sum(measure(p) for p in sorted(OUT.iterdir()) if p.is_dir() and p.name.split('-')[0] in groups))
