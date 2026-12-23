"""Read only. Analyse USB PnP L and R, without accessing the board."""
from play import OUT,rom,wave,np,json
import csv

def review(path):
    log=json.loads((path/'log.json').read_text())
    with wave.open(str(path/'capture.wav')) as w:
        assert w.getparams()[:3]==(2,2,48000)
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    tab=np.frombuffer(rom[:256],np.uint8).reshape(8,32).astype(float)
    models=np.abs(np.fft.rfft(tab,axis=1)[:,1:])*np.sinc(np.arange(1,17)/32)
    models/=np.linalg.norm(models,axis=1,keepdims=True)
    hz=np.fft.rfftfreq(131072,1/48000)
    clips=int(np.sum(abs(x)>=32767))
    print(path.name,'clips L+R',clips,'duration',len(x)/48000)
    short=log[-1]['u']>len(x)/48000
    if short: print('TRUNCATED: excluding this entire recording from spectral analysis')
    rows=[]
    for j,l in enumerate(log):
        a=(path/f'{j}.addr').read_bytes()
        r=(path/f'{j}.read').read_bytes()
        assert len(a)==l['n'] and r[::2]==r[1::2]==a
        mode=l['name']
        if short: continue
        y=x[round((l['t']+.11)*48000):round((l['u']-.09)*48000)]
        z=abs(np.fft.rfft((y-y.mean(axis=0))*np.hanning(len(y))[:,None],131072,axis=0))*4/len(y)
        for c in (0,1):
            def peak(f,width):
                lo,hi=np.searchsorted(hz,[f-width,f+width])
                k=lo+z[lo:hi,c].argmax()
                return hz[k],z[k,c]
            k=np.argmax(z[:,c]*(hz>40))
            row=dict(name=mode,channel='LR'[c],read_bytes=len(r),clip_window=int((abs(y[:,c])>=32767).sum()),
                     dominant_Hz=round(hz[k],3),amp256=round(peak(256,6)[1],2),amp513=round(peak(513,6)[1],2))
            if mode.startswith(('wave','test')):
                idx=int(mode[4:])
                points=np.frombuffer(a[:32],np.uint8)
                assert a==a[:32]*(len(a)//32) and (points//32==idx).all()
                if mode.startswith('wave'):
                    assert a[:32]==bytes(range(32*idx,32*(idx+1)))
                templates=models
                if mode.startswith('test'):
                    templates=np.abs(np.fft.rfft(tab[:,points%32],axis=-1)[:,1:])*np.sinc(np.arange(1,17)/32)
                    templates/=np.maximum(1e-9,np.linalg.norm(templates,axis=-1,keepdims=True))
                v=np.array([peak(256.4*h,10)[1] for h in range(1,17)])
                scores=templates@v/max(1,np.linalg.norm(v))
                row.update(match=int(scores.argmax()),cosine=round(scores[idx],4),
                           next_best=round(max(np.delete(scores,idx)),4))
                row.update({f'h{h+1}':round(val,2) for h,val in enumerate(v)})
            rows.append(row)
            if not c: print(*list(row.values())[:9])
    if short: return sum(l['n']*2 for l in log)
    if path.name.startswith(('tone','quiet')):
        for c in 'LR':
            amps=np.array([[r['amp256'],r['amp513']] for r in rows if r['channel']==c])
            print(c,'same stimulus dB',np.round(20*np.log10([min(amps[1,0],amps[4,0])/max(amps[0,0],1),amps[2,1]/max(amps[3,1],1)]),2))
    with (path/'metrics.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    return sum(l['n']*2 for l in log)

if __name__=='__main__':
    if not __debug__: raise RuntimeError('Use python without -O')
    for file in OUT.glob('memory*.csv'):
        with file.open() as f: rows=list(csv.DictReader(f))
        assert len(rows)==5634 and all(r['read1']==r['read2']==r['expected'] for r in rows)
        print(file.name,2*len(rows),'OK')
    print('Audio address readbacks',sum(review(p) for p in sorted(OUT.iterdir()) if p.is_dir()))
