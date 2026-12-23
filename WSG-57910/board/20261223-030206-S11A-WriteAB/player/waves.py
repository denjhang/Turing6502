from digital import *
from capture import capture
def bench(tx,*args):
    t.check_rom()
    t.reset(tx)
    try:
        for ix,(freq,vol) in enumerate([(261.6256,5),(440,2),(659.255,5)]):
            path=root/f'waves{ix}'
            assert not path.with_suffix('.wav').exists()
            with capture(path.with_suffix('.wav')) as pos, path.with_suffix('.log').open('w',newline='') as f:
                time.sleep(.22)
                a=csv.writer(f)
                for w in (0,1,2,3,4,5,6,7):
                    k=round(freq*h.M/h.FS)
                    seed=h.encode([(k,0,w,vol),(1,0,2,0),(1,0,2,0),(25001,0,2,0)])
                    init(tx,seed)
                    tx(h.start(True),1)
                    st=pos()
                    lim=time.perf_counter()+6
                    while pos()-st<.44 and time.perf_counter()<lim:time.sleep(.01)
                    end=pos()
                    tx(h.stop(True),1)
                    got=tx(t.snap,32)
                    parts=h.decode(got)
                    a.writerow([freq,vol,w,st,end,k,parts[0][0],got.hex()])
                    f.flush()
                    t.reset(tx)
    finally:t.reset(tx)
if __name__=='__main__':
    h.bench=bench
    h.main()
