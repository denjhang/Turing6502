import csv, time,sys
from pathlib import Path
import host as h
from capture import capture
root=Path(__file__).resolve().parents[1]/sys.argv.pop(1)
freq0=float(sys.argv.pop(1));wave0=int(sys.argv.pop(1));root.mkdir()
def bench(tx,*args):
    snap=b''.join(h.get(i) for i in range(32))
    def init(seed):
        tx(h.SAFE+b''.join(h.put(i,seed[i]) for i in range(32)))
        assert tx(snap,32)==seed
    def silence():
        tx(h.stop(True),1)
        init(bytes(32))
        tx(h.start(False),1)
        time.sleep(.006)
        tx(h.stop(False),1)
        assert tx(snap,32)==bytes(32)
    silence()
    with capture(root/'sweep.wav') as pos, (root/'windows.csv').open('w',newline='') as f:
        a=csv.writer(f)
        a.writerow(['hz','wave','code','start','end','ok','got'])
        try:
            for freq in [freq0]:
                for wave in (wave0,):
                    print('freq',freq,'wave',wave,flush=True)
                    for lev in (range(16) if freq==440 else range(15,-1,-1)):
                        k=round(freq*h.M/h.FS)
                        seed=h.encode([(k,0x80000,wave,lev)]+[(0,0,0,0)]*3)
                        for attempt in range(3):
                            init(seed)
                            tx(h.start(True),1)
                            t0=pos()
                            deadline=time.perf_counter()+7
                            while pos()-t0<.355:
                                if time.perf_counter()>deadline:raise IOError('capture stalled')
                                time.sleep(.01)
                            t1=pos()
                            tx(h.stop(True),1)
                            got=tx(snap,32)
                            ok=(h.decode(got)[0][0]==k and got[20:]==seed[20:] and h.decode(got)[0][1]!=0x80000)
                            a.writerow([freq,wave,lev,t0,t1,int(ok),got.hex()])
                            f.flush()
                            if ok:break
        finally:
            silence()
            print('muted RAM zero verified')
if __name__=='__main__':
    assert not (root/'sweep.wav').exists()
    h.bench=bench
    h.main()
