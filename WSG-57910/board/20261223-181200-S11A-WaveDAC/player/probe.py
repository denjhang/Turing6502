"""S11A short control measurements. No host sample generation."""
import csv,time
import host as h
from retest import root,capture
def tests():
    k=round(440*h.M/h.FS)
    for w in [0,2,1,4]:
        for idx in [0,1,2,3,4]:
            yield f'w{w}-ch{idx}',[(k,0,w,1) if i==idx or idx==4 else (0,0,0,0) for i in range(4)]
    # ROM triangle sample 7 and 23 are codes 7 and 8. Compare with fixed one-bit phase toggle.
    for lev in [0,1,2,4,8,15,7,8,4,2,1,0]:
        yield f'small-{lev}',[(1<<19,7<<15,1,lev)]*4
    for lev in [1,2,4,8,15,7,8,4,2,1]:
        yield f'single-{lev}',[(1<<19,7<<15,1,lev)]+[(0,0,0,0)]*3
def run(tx,*args):
    p=root/'probe'
    p.mkdir()
    snap=b''.join(h.get(i) for i in range(32))
    def put(seed):
        tx(h.SAFE+b''.join(h.put(i,seed[i]) for i in [20,21,22,23,*range(20),*range(24,32)]))
        got=tx(snap,32)
        if got!=seed:raise IOError(('init',got.hex(),seed.hex()))
    def mute():
        tx(h.stop(True),1)
        put(bytes(32))
        tx(h.start(False),1)
        time.sleep(.006)
        tx(h.stop(False),1)
        if tx(snap,32)!=bytes(32):raise IOError('clear verify')
        print('muted, verified 32 zero bytes',flush=True)
    mute()
    with capture(p/'sweep.wav') as pos,(p/'windows.csv').open('x',newline='') as f:
        a=csv.writer(f)
        a.writerow(['name','start','end','ok','seed','got'])
        try:
            for name,params in tests():
                seed=h.encode(params)
                put(seed)
                tx(h.start(True),1)
                t0=pos()
                deadline=time.perf_counter()+1
                while pos()-t0<.32:
                    if time.perf_counter()>deadline:raise IOError('capture stalled')
                    time.sleep(.005)
                t1=pos()
                tx(h.stop(True),1)
                got=tx(snap,32)
                d=h.decode(got)
                phase={(d[i][1]-r[1])%h.M for i,r in enumerate(params) if r[0]}
                ok=(len(phase)==1 and (params[0][0]==1<<19 or phase!={0}) and got==h.encode([(k,d[i][1] if k else p,w,v) for i,(k,p,w,v) in enumerate(params)]))
                a.writerow([name,t0,t1,int(ok),seed.hex(),got.hex()])
                f.flush()
                if not ok:print('phase or register mismatch',name,got.hex(),flush=True)
        finally:mute()
if __name__=='__main__':
    h.bench=run
    h.main()
