from analyze import *
from bulk import series
import json
for p in sorted(OUT.glob('*.input')):
    stats=json.loads(p.with_suffix('.json').read_text())
    rx=p.with_suffix('.bin').read_bytes()
    tx=p.read_bytes()
    assert tx==b''.join(b for _,b in series(p.stem.split('-')[0]))
    if tx!=rx[::2] or tx!=rx[1::2]:
        print('FAIL',p.stem,len(rx),'reads')
        continue
    with wave.open(str(p.with_suffix('.wav'))) as w:
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    print(p.stem,len(tx),'verified; capture s',len(x)/48000,'expected end',round(stats['total']+stats['start'],3))
    print('time margin incl. stalls ms',round((stats['total']-len(tx)/8204)*1000,1))
    t=stats['start']
    for tag,n in stats['blocks']:
        u=t+n/8204
        margin=max(.09,stats['total']-len(tx)/8204+.025)
        a=x[round((t+margin)*48000):round((u-.05)*48000),0]
        if len(a)<1000 or u>len(x)/48000:
            print(tag,'incomplete');t=u;continue
        a-=a.mean()
        y=abs(np.fft.rfft(np.hanning(len(a))*a,n=262144))*4/len(a)
        f=np.fft.rfftfreq(262144,1/48000)
        k=np.argmax(y*(f>25))
        print(tag,'peak',round(float(f[k]),2),db(y[k]),'RMS',db(np.std(a)),'min20ms',min(db(np.std(a[i:i+960])) for i in range(0,len(a)-960,480)),'tones',*[db(max(y[abs(f-h)<3])) for h in [256.35,261.63,329.63,392]])
        t=u
