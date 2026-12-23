import time,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'11A'))
import host as h
def test(tx,*_):
    snap=b''.join(h.get(i) for i in range(32))
    def init(b):
        tx(h.SAFE+b''.join(h.put(i,b[i]) for i in [20,21,22,23,*range(20),*range(24,32)]))
        return tx(snap,32)
    tx(h.stop(False),1)
    try:
        for t in (.01,.37,.37):
            seed=h.encode([(round(440*h.M/h.FS),0x80000,2,0)]+[(0,0,0,0)]*3)
            first=init(seed)
            print('seed',seed.hex(),'initial',first.hex(),flush=True)
            if first!=seed:
                print('FAIL initial');return
            try:
                tx(h.start(False),1)
                time.sleep(t)
            finally:
                tx(h.stop(False),1)
            a,b=tx(snap,32),tx(snap,32)
            print(t,'post',a.hex(),b.hex(), 'diff addr/seed/post/repeat',[(i,x,y,z) for i,(x,y,z) in enumerate(zip(seed,a,b)) if x!=y or y!=z],flush=True)
            if seed!=a or a!=b:
                print('FAIL hold',h.decode(a));return
        print('PASS all three')
    finally:
        print('zero readback',init(bytes(32)).hex())
if __name__=='__main__':
    h.bench=test
    h.main()
