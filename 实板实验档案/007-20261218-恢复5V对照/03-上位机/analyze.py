from pathlib import Path
import wave,csv,math
import numpy as np
OUT=Path(__file__).resolve().parents[1]/'04-原始数据'
def db(a):return round(20*math.log10(max(a,1.e-8)/32768),2)
def load(p):
    with wave.open(str(p),'rb') as w:
        assert w.getframerate()==48000
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(float).reshape(-1,2)
    print(p.name,len(x)/48000,'s clipped',int(np.sum(abs(x)>=32767)))
    return x,list(csv.DictReader(p.with_suffix('.csv').open()))
def band(x,t,u,targets,margin=.09):
    a=x[round((t+margin)*48000):round((u-margin)*48000)]
    a=a-a.mean(0)
    y=abs(np.fft.rfft(a*np.hanning(len(a))[:,None],n=131072,axis=0))*4/len(a)
    f=np.fft.rfftfreq(131072,1/48000)
    return [([db(y[abs(f-hz)<3,i].max()) for hz in targets],round(f[np.argmax(y[:,i]*(f>25))],2)) for i in [0,1]]
if __name__=='__main__':
    for pat in ('sram','direct','fb'):
        for p in OUT.glob(pat+'-*.wav'):
            x,rows=load(p)
            for k in dict.fromkeys(q.get('block',q['mode']) for q in rows):
                z=[q for q in rows if q.get('block',q['mode'])==k]
                if pat!='fb':
                    assert len(z)==512
                    for q in z:
                        n=3 if pat=='sram' else 2
                        assert bytes.fromhex(q['reads_hex'])==bytes([int(q['A'])]*n+[int(q['B'])]*n)
                    print(k,z[0]['mode'],band(x,float(z[0]['t0']),float(z[-1]['t1']),[80,128]))
                else:
                    exp=0
                    for i,q in enumerate(z):
                        shift=0 if int(q['step'])<256 else 12
                        assert int(q['phase_read'])==int(q['phase_read2'])==exp>>shift
                        if k!='pause' or not 160<=i<416:exp=(exp+int(q['step']))%(256<<shift)
                        assert int(q['next_phase'])==exp and int(q['next_read'])==int(q['next_read2'])==exp>>shift
                        assert q['s1']==q['s2']==q['sample']
                    print(k,band(x,float(z[0]['before']),float(z[-1]['after']),[int(z[0]['step'])*400/(256<<shift)]))
