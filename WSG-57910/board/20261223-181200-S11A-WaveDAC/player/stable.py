"""S11A only, old 9 digital chips. Hardware single-voice metrology, no PC playback."""
import time,csv,sys
from pathlib import Path
import host as h
from capture import capture
root=Path(__file__).resolve().parents[1]
def run(tx,*args):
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
    for fr,w in [(440,0),(440,2),(659.255,0),(659.255,2)]:
        p=root/'stable'/f'v{fr}-{w}'
        p.mkdir()
        with capture(p/'sweep.wav') as pos,(p/'windows.csv').open('x',newline='') as f:
            a=csv.writer(f)
            a.writerow(['hz','wave','code','start','end','ok','got'])
            try:
                print(fr,w,flush=True)
                for lev in (range(16) if fr==440 else range(15,-1,-1)):
                    k=round(fr*h.M/h.FS)
                    seed=h.encode([(k,0x80000,w,lev)]+[(0,0,0,0)]*3)
                    for attempt in range(3):
                        put(seed)
                        tx(h.start(True),1)
                        t0=pos()
                        deadline=time.perf_counter()+1.5
                        while pos()-t0<.37:
                            if time.perf_counter()>deadline:raise IOError('capture stalled')
                            time.sleep(.007)
                        t1=pos()
                        tx(h.stop(True),1)
                        got=tx(snap,32)
                        k1,phase,_,_=h.decode(got)[0]
                        ok=(k1==k and phase!=0x80000 and got[20:]==seed[20:] and got==h.encode([(k,phase,w,lev)]+[(0,0,0,0)]*3))
                        a.writerow([fr,w,lev,t0,t1,int(ok),got.hex()])
                        f.flush()
                        if ok:break
                        print('readback mismatch',lev,got.hex(),flush=True)
                    if not ok:raise IOError('repeat mismatch')
            finally:mute()
if __name__=='__main__':
    h.bench=run
    h.main()

