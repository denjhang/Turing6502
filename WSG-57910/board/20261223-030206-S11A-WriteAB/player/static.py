from digital import *
from capture import capture
def point(w,n):
    return t.begin()+t.put(16,n)+t.put(20,(w<<4)|3)+t.finish()+t.wait(70)
def bench(tx,*args):
    t.reset(tx)
    t.check_rom()
    try:
        for idx,(wa,wb) in enumerate([(2,0),(4,1),(3,5),(6,7)]):
            path=root/f'points{idx}'
            assert not path.with_suffix('.wav').exists()
            with capture(path.with_suffix('.wav')) as pos, path.with_suffix('.log').open('w',newline='') as f:
                time.sleep(.15)
                a=csv.writer(f)
                for w in [wa,wb]:
                    for n in range(16):
                        # all step words zero, alternate target and (wave 2, phase 0)
                        seed=h.encode([(0,0,2,3)]+[(0,0,0,0)]*3)
                        init(tx,seed)
                        st=pos()
                        msg=t.setup+t.finish()+(point(w,n)+point(2,0))*14+t.begin()
                        tx(msg+b'\x81',1)
                        end=pos()
                        got=tx(t.snap,32)
                        a.writerow([w,n,st,end,int(got==seed)])
                        f.flush()
                    print(idx,w,end,flush=True)
                t.reset(tx)
    finally:t.reset(tx)
if __name__=='__main__':
    h.bench=bench
    h.main()
