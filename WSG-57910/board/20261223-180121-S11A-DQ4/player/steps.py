"""Short S11A static step test. Hold identical K=0 and V=1 on all channels."""
import csv,time
from retest import h,root,capture
def run(tx,*args):
    p=root/'steps'
    p.mkdir()
    snap=b''.join(h.get(i) for i in range(32))
    def init(b):
        tx(h.SAFE+b''.join(h.put(i,b[i]) for i in range(32)))
        if tx(snap,32)!=b:raise IOError('initial readback')
    def mute():
        tx(h.stop(False),1)
        init(bytes(32))
        tx(h.start(False),1)
        time.sleep(.01)
        tx(h.stop(False),1)
        if tx(snap,32)!=bytes(32):raise IOError('mute readback')
        print('muted, verified 32 zero bytes',flush=True)
    mute()
    with capture(p/'steps.wav') as pos,(p/'windows.csv').open('x',newline='') as f:
        a=csv.writer(f)
        a.writerow(['ref','test','wave','start','end','ok','got'])
        try:
            for ref,t,w in [(0,i,2) for i in range(16)]+[(8,i,2) for i in [0,4,7,8,9,12,15]]+[(0,8,4),(0,8,2),(0,0,2)]:
                def data(i):return h.encode([(0,i<<16,w,1)]*4)
                init(data(ref))
                tx(h.start(False),1)
                time.sleep(.04)
                t0=pos()
                for i in [t,ref]*7:
                    tx(h.stop(False),1)
                    tx(b''.join(h.put(j,i) for j in range(16,20)))
                    if tx(snap,32)!=data(i):raise IOError(('held phase',ref,t,i))
                    tx(h.start(False),1)
                    time.sleep(.027)
                t1=pos()
                tx(h.stop(False),1)
                got=tx(snap,32)
                ok=got==data(ref) and t1-t0>.33
                a.writerow([ref,t,w,t0,t1,int(ok),got.hex()])
                f.flush()
                if not ok:raise IOError(('end',ref,t,got.hex()))
        finally:mute()
if __name__=='__main__':
    h.bench=run
    h.main()
