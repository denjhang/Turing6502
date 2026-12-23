"""S11A only, zero volume. Verify stationary and moving RAM after autonomous runs."""
import csv,time
from retest import h,root
def run(tx,*_):
    snap=b''.join(h.get(i) for i in range(32))
    def init(data):
        tx(h.SAFE+b''.join(h.put(i,data[i]) for i in range(32)))
        if tx(snap,32)!=data:raise IOError('init mismatch')
    with (root/'wb.csv').open('x',newline='') as f:
        a=csv.writer(f)
        a.writerow(['wb','ms','frames_mod','ok','seed','expected','got'])
        try:
            tx(h.stop(False),1)
            for j in range(24):
                wb=j%3!=0
                ms=[12,40,320][(j//3+j)%3]
                seed=h.encode([(1,h.M-1,0,0),(0x4bb2,0,2,0),(0x12345,0x7ffff,1,0),(0,0,4,0)])
                init(seed)
                tx(h.start(wb),1)
                time.sleep(ms/1000)
                tx(h.stop(wb),1)
                got=tx(snap,32)
                n=(h.decode(got)[0][1]+1)%h.M if wb else 0
                want=h.encode([(k,(p+k*n)%h.M,w,v) for k,p,w,v in h.decode(seed)])
                ok=(not wb or n>0) and got==want
                a.writerow([int(wb),ms,n,int(ok),seed.hex(),want.hex(),got.hex()])
                f.flush()
                if not ok:print('mismatch',j,wb,ms,flush=True)
        finally:
            tx(h.stop(False),1)
            init(bytes(32))
            tx(h.start(False),1)
            time.sleep(.01)
            tx(h.stop(False),1)
            if tx(snap,32)!=bytes(32):raise IOError('clear verify')
            print('muted, verified 32 zero bytes')
if __name__=='__main__':
    h.bench=run
    h.main()
