"""Offline only. Report the fundamental, normalized separately in each take."""
from curve import block
from analyze import *
import json
def wav(p):
    with wave.open(str(p.with_suffix('.wav'))) as w:
        assert w.getframerate()==48000
        return np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2)[:,0].astype(float)
def measure(x,t,u,f):
    assert u<=len(x)/48000+.01, (u,len(x)/48000)
    # Pick the median of overlapping sections to tolerate brief host stalls.
    amps=[];freqs=[]
    width=.088 if f>=100 else .18
    for start in np.linspace(t+.031,u-.024-width,7):
        a=x[round(start*48000):round((start+width)*48000)]
        y=abs(np.fft.rfft((a-a.mean())*np.hanning(len(a)),n=65536))*4/len(a)
        ff=np.fft.rfftfreq(65536,1/48000)
        k=np.argmax(y*(abs(ff-f)<max(2.5,f*.004)))
        amps.append(y[k]);freqs.append(ff[k])
    return float(np.median(amps)),float(np.median(freqs))
def volume():
    data=[]
    for folder in [OUT.parent/'05-上一轮对照',OUT]:
        for pat in ('levels16','plain','spread'):
            for p in sorted(folder.glob(pat+'-*.json')):
                x=wav(p)
                meta=json.loads(p.read_text())
                if pat=='levels16':
                    seq=p.with_suffix('.input').read_bytes()
                    rx=p.with_suffix('.bin').read_bytes()
                    assert rx[::2]==rx[1::2]==seq
                    a=meta['start']
                    # Original run had up to 93 ms extra elapsed. Check the central portion.
                    windows=[(k,a+k*2048/8204+.073,a+(k+1)*2048/8204) for k in range(16)]
                else:
                    windows=[(q['v'],q['start'],q['end']) for q in meta]
                    for v,t,u in windows:
                        rx=p.with_suffix('.'+str(v)+'.bin').read_bytes()
                        assert rx[::2]==rx[1::2]==block(v,pat)
                if windows[-1][2]>len(x)/48000+.01:
                    print('Incomplete',p.stem);continue
                vs=np.array([measure(x,t,u,261.63)[0] for v,t,u in sorted(windows)])
                rel=vs/vs[-1]
                label=('006' if folder==OUT else '005')+'-'+p.stem
                print(label,'up' if windows[0][0]==0 else 'down','max',int(abs(x).max()),'relative %',np.round(rel*100,1).tolist())
                print('RMS err 4..15',round(100*np.mean((rel[4:]-np.arange(4,16)/15)**2)**.5,2),'percentage points')
                data.append([label,*rel])
    with (OUT/'relative-volume.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['take',*range(16)])
        w.writerow(['linear',*(k/15 for k in range(16))]);w.writerows(data)
def sweep():
    data=[]
    for p in sorted(OUT.glob('sweep-*.json')):
        x=wav(p);m=json.loads(p.read_text());fs=8204 if m['delay']==14 else 15255
        r=[]
        for i,b in enumerate(m['blocks']):
            k=b['period']
            y=p.with_suffix('.'+str(i)+'.bin').read_bytes()
            assert y[::2]==y[1::2]==bytes((126 if j%k<k//2 else 130) if k else 128 for j in range(m['n']))
            if not k:continue
            a,h=measure(x,b['start'],b['end'],fs/k)
            r.append((k,h,a,b['end']-b['start']))
        ref=np.median([a for k,h,a,d in r if k==(16 if fs==8204 else 30)])
        print(p.stem)
        for k,h,a,d in r:
            nom=fs/k
            data.append([p.stem,k,nom,h,20*np.log10(a/ref),d])
            print(round(nom,1),round(h,1),round(float(20*np.log10(a/ref)),2))
    with (OUT/'relative-sweep.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['take','period','target','measured','dB_vs_approx_510Hz','s']);w.writerows(data)
def center():
    for p in OUT.glob('center-*.json'):
        x=wav(p);meta=json.loads(p.read_text())
        a=[]
        for i,b in enumerate(meta):
            v=p.with_suffix('.'+str(i)+'.bin').read_bytes()
            assert v[::2]==v[1::2]==bytes([b['lo']]*16+[b['hi']]*16)*48
            a.append(measure(x,b['t'],b['end'],256.35)[0])
        for i in range(1,len(a),2):
            print('delta',meta[i]['d'],'vs 4:',round(20*math.log10(a[i]/math.sqrt(a[i-1]*a[i+1])),2),'dB')
if __name__=='__main__':
    volume();sweep();center()
