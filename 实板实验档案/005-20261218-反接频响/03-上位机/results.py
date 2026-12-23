from analyze import *
from music import render
import json
for p in sorted(OUT.glob('music*.json')):
    meta=json.loads(p.read_text())
    with wave.open(str(p.with_suffix('.wav'))) as w:
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    print(p.stem,'peak',np.max(abs(x)),'wav',len(x)/48000,'test',round(meta['seconds'],3))
    for b in meta['blocks']:
        tag=b['tag']
        y=p.with_suffix('.'+tag+'.bin').read_bytes()
        assert y[::2]==y[1::2]==render(tag,b['frames'],meta['fs_design'])
        t=b['start']
        u=t+b['ends'][-1]
        if u>len(x)/48000+.02:
            print(tag,'INCOMPLETE');continue
        a=x[round((t+.08)*48000):round((u-.08)*48000),0]
        a=a-a.mean()
        size=262144
        z=abs(np.fft.rfft(np.hanning(len(a))*a,n=size))*4/len(a)
        f=np.fft.rfftfreq(size,1/48000)
        k=np.argmax(z*(f>25))
        hz=[261.63,329.63,392.0]
        bins=[np.argmax(z*(abs(f-h)<4)) for h in hz]
        print(tag,b['frames'],'peak',round(float(f[k]),2),db(z[k]),'dBFS | C E G',*[db(z[j]) for j in bins],'| near',*[round(float(f[j]),2) for j in bins],
              '| min20ms rms',min(db(np.std(a[i:i+960])) for i in range(0,len(a)-960,480)))
for p in sorted(OUT.glob('repeat*.wav')):
    x,rows=load(p)
    for k in dict.fromkeys(q['block'] for q in rows):
        z=[q for q in rows if q['block']==k]
        assert len(z)==512 and all(bytes.fromhex(q['reads_hex'])==bytes([int(q['A'])]*2+[int(q['B'])]*2) for q in z)
        start,end=float(z[0]['t0']),float(z[-1]['t1'])
        print(k,z[0]['mode'],band(x,start,end,[80,128])[0] if end<=len(x)/48000 else 'INCOMPLETE')
