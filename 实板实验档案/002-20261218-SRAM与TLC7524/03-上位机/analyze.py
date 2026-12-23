import numpy as np, csv,wave,sys
from pathlib import Path
base=Path(__file__).resolve().parents[1]/'04-原始数据'
for p in sorted(base.glob('*.wav')):
    with wave.open(str(p),'rb') as w:
        rate=w.getframerate()
        x=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').reshape(-1,w.getnchannels()).astype(float)
    print(p.name,'frames',len(x),'max',np.max(abs(x),axis=0),'clip',np.sum(abs(x)>=32767,axis=0))
    rows=list(csv.DictReader(p.with_suffix('.csv').open()))
    print('transactions',len(rows),'mismatched',sum(r['code']!=r['C_before'] or r['code']!=r['C_after'] for r in rows))
    for tag in ('control','low','high'):
        rr=[r for r in rows if r['phase']==tag]
        if len(rr)<2:continue
        t0,t1=[float(r['s_after']) for r in (rr[0],rr[-1])]
        print(tag,len(rr),'s',round(t0,3),round(t1,3),'host Hz',round((len(rr)-1)/2/(t1-t0),3))
        for i in range(x.shape[1]):
            y=x[round((t0+.1)*rate):round((t1-.1)*rate),i]
            y-=y.mean()
            f=np.fft.rfftfreq(len(y),1/rate)
            a=abs(np.fft.rfft(y*np.hanning(len(y))))*4/len(y)
            a[f<30]=0
            strongest=f[np.argmax(a)]
            def db(v):return round(20*np.log10(max(v,1e-8)/32768),1)
            print(i,'RMS dBFS',db(np.mean(y*y)**.5),'peak Hz',round(strongest,2),'amp dBFS',db(max(a)),'125,250 Hz band peaks',[db(max(a[abs(f-hz)<5])) for hz in (125,250)])
