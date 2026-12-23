"""Offline only. Power summed over Hann-windowed frequency bands."""
import csv, sys
import numpy as np
import single as s
import trio as w

def measure(p,test):
    x,log=w.audio(p)
    expected=s.rows(test) if test!='pilot' else w.pilot()
    assert len(expected)==len(log)
    initial,end=(p/'restore.txt').read_text().strip().split(' -> ')
    assert initial.lower()==end.lower()
    count=0
    results=[]
    for j,((name,addr,notes,gains),row) in enumerate(zip(expected,log)):
        assert name==row['label'] and row['errors']==0 and row['n']==len(addr)
        assert addr==(p/f'{j}.addr').read_bytes()
        r=(p/f'{j}.read').read_bytes()
        assert r[::2]==r[1::2]==addr
        count+=len(r)
        tones=notes or ([s.RATE/512] if test=='pilot' else [s.RATE/480])
        if name=='silent' and test in ('chord','decay','steps'): tones=expected[1][2]
        if test=='decay' and name!='silent':
            for section,offset in [('attack',.08),('tail',1.25)]:
                analyze(x,row,tones,name+'_'+section,offset,.32,results)
            continue
        n=.52 if test=='chord' and name!='silent' else .22
        analyze(x,row,tones,name,.08,n,results)
    print(count,'read bytes verified, restored',end)
    with (p/'bands.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

def analyze(x,row,tones,name,offset,n,results):
        a=round((row['t']+offset)*48000)
        y=x[a:a+round(48000*n)]
        assert len(y)==round(48000*n) and (row['u']-row['t'])>n+offset
        win=np.hanning(len(y))
        hz=np.fft.rfftfreq(len(y),1/48000)
        power=2*abs(np.fft.rfft((y-y.mean(0))*win[:,None],axis=0))**2/(len(y)*np.sum(win**2)*32768**2)
        for ch in range(2):
            def db(mask):
                return round(float(10*np.log10(max(1e-16,power[mask,ch].sum()))),2)
            band=16 if n==.22 else 9
            fs=[db(abs(hz-f)<=band) for f in tones]
            base=db(np.any([abs(hz-f)<=band for f in tones],axis=0))
            harsh=db((hz>=2000)&(hz<=5000))
            noise=db((hz>=5000)&(hz<=18000))
            results.append(dict(label=name,ch=ch,**{f'f{k}':v for k,v in enumerate(fs)},total=base,mid=harsh,high=noise,mid_rel=round(harsh-base,2)))
            if ch==0: print(name,fs,harsh,noise,round(harsh-base,1))

if __name__=='__main__': measure(w.ROOT/'记录'/sys.argv[1],sys.argv[2])

