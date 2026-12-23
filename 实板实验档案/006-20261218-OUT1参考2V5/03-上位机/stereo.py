from pathlib import Path
import csv,wave,numpy as np
def db(v):return round(20*np.log10(max(float(v),1e-10)/32768),1)
for path in sorted((Path(__file__).resolve().parents[1]/'04-原始数据').glob('ram-*.wav')):
    rows=list(csv.DictReader(path.with_suffix('.csv').open()))
    with wave.open(str(path),'rb') as w:
        rate=w.getframerate()
        x=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype(float).reshape(-1,2)
    print(path.name,len(rows),'frames sent',sum(r['code']!=r['C_before'] or r['code']!=r['C_after'] for r in rows),'errors','peaks',np.max(abs(x),axis=0))
    for tag,hz in [('control',125),('low',125),('high',250),('inhibit',337),('bit4',337),('bit3',557),('bit4b',557),('pulse',400),('wide',400),('open',400)]:
        if path.stem.startswith('gate-'):
            if tag=='inhibit': hz=400
            elif tag not in ('pulse','wide','open'):continue
        rr=[r for r in rows if r['phase']==tag]
        if len(rr)<2:continue
        t=np.array([float(r['s_after']) for r in rr])
        a=x[int(rate*(t[0]+.12)):int(rate*(t[-1]-.12))].copy()
        if len(a)<rate/3:continue
        a-=a.mean(0)
        f=np.fft.rfftfreq(len(a),1/rate)
        y=np.fft.rfft(a*np.hanning(len(a))[:,None],axis=0)*4/len(a)
        band=(np.abs(f-hz)<9)
        k=np.argmax(np.abs(y).sum(1)*band)
        print(tag,'host',round(.5*(len(t)-1)/(t[-1]-t[0]),2),'Hz; target band peak',round(f[k],2),'Hz','LR corr',round(np.corrcoef(a.T)[0,1],3),'phase diff',round(np.angle(y[k,0]*np.conj(y[k,1]),deg=True),1))
        for i,ch in enumerate('LR'):
            z=abs(y[:,i])
            top=np.argmax(z*(f>25))
            local=np.median(z[(abs(f-hz)<80)&(abs(f-hz)>12)])
            print(ch,'RMS',db(np.mean(a[:,i]**2)**.5),'max Hz,dBFS',round(f[top],1),db(z[top]),'target band dBFS',db(max(z[band])),'local floor',db(local))

