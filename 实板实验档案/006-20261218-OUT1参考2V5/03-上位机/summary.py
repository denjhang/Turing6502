from relative import *
from wide import codes
import hashlib
d=OUT.parent
def summarize():
    reference=None
    with (d/'volume.csv').open('w',newline='') as fp:
        w=csv.writer(fp)
        w.writerow(['run','take','direction','quiet_median','last_vs_quiet_db','clipped','rmse4_pp_if_detected',*range(16)])
        for folder in [d/'05-上一轮对照',OUT,d/'06-旋钮调大后']:
            for p in sorted(folder.glob('*.json')):
                if not p.name.startswith(('levels16','wide')):continue
                x=wav(p)
                m=json.loads(p.read_text())
                if p.name.startswith('levels16'):
                    seq=p.with_suffix('.input').read_bytes()
                    if reference is None:reference=seq
                    r=p.with_suffix('.bin').read_bytes()
                    assert seq==reference==r[::2]==r[1::2]
                    a=m['start']
                    windows=[(k,a+k*2048/8204+.073,a+(k+1)*2048/8204) for k in range(16)]
                else:
                    windows=[(b['v'],b['start'],b['end']) for b in m]
                    for b in m:
                        r=p.with_suffix('.'+str(b['v'])+'.bin').read_bytes()
                        assert r[::2]==r[1::2]==codes(b['span'],b['v'])
                if windows[-1][-1]>len(x)/48000:continue
                a=np.array([measure(x,t,u,261.63)[0] for v,t,u in sorted(windows)])
                q=np.median(a[:4]) if p.name.startswith('levels16') else a[0]
                db=20*np.log10(a[-1]/q)
                err=100*np.mean((a[4:]/a[-1]-np.arange(4,16)/15)**2)**.5 if db>12 else None
                print(folder.name[:2],p.stem,round(q,1),round(a[-1],1),round(db,1),err)
                w.writerow([folder.name[:2],p.stem,'up' if windows[0][0]==0 else 'down',q,db,int(np.sum(abs(x)>=32767)),err,*a])
    print(hashlib.sha256(reference).hexdigest())
if __name__=='__main__':summarize()
