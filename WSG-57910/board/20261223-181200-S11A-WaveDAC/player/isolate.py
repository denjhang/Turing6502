"""S11A. Compare the same silent tuning words with and without writeback."""
import csv,time
from retest import h,root
def run(tx,*_):
    snap=b''.join(h.get(i) for i in range(32))
    def init(b):
        tx(h.SAFE+b''.join(h.put(i,b[i]) for i in [20,21,22,23,*range(20),*range(24,32)]))
        if tx(snap,32)!=b:raise IOError('initial mismatch')
    with (root/'isolate.csv').open('x',newline='') as f:
        a=csv.writer(f)
        a.writerow(['round','wave','wb','check','seed','got','repeat','K','kOK','ok'])
        try:
            tx(h.stop(False),1)
            for j in range(12):
                for wb in (False, True):
                    w=[2,0,2][j%3]
                    k=round(440*h.M/h.FS)
                    seed=h.encode([(k,0x80000,w,0)]+[(0,0,0,0)]*3)
                    init(seed)
                    tx(h.start(wb),1)
                    time.sleep(.37)
                    tx(h.stop(wb),1)
                    got=tx(snap,32)
                    twice=tx(snap,32)
                    k1,phase,_,_=h.decode(got)[0]
                    ok=(twice==got and (got==seed if not wb else (phase!=0x80000 and got==h.encode([(k,phase,w,0)]+[(0,0,0,0)]*3))))
                    a.writerow([j,w,int(wb),int(twice==got),seed.hex(),got.hex(),twice.hex(),hex(k1),int(k1==k),int(ok)])
                    f.flush()
                    print(j,w,int(wb),int(ok),hex(k1),flush=True)
        finally:
            tx(h.stop(False),1)
            init(bytes(32))
            tx(h.start(False),1)
            time.sleep(.008)
            tx(h.stop(False),1)
            if tx(snap,32)!=bytes(32):raise IOError('clear verify')
            print('muted, verified 32 zero bytes',flush=True)
if __name__=='__main__':
    h.bench=run
    h.main()
