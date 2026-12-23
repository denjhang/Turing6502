from digital import *
from capture import capture
def point(w,n,v):
    return t.begin()+t.put(16,n)+t.put(20,(w<<4)|v)+t.finish()+t.wait(70)
def bench(tx,*args):
    t.reset(tx)
    t.check_rom()
    try:
        for idx,(wa,wb) in enumerate([(1,3),(5,15)]):
            path=root/f'gate{idx}'
            assert not path.with_suffix('.wav').exists()
            with capture(path.with_suffix('.wav')) as pos, path.with_suffix('.log').open('w',newline='') as f:
                time.sleep(.15)
                a=csv.writer(f)
                for v in [wa,wb]:
                    for n in range(16):
                        # all step words zero, modulate volume only
                        seed=h.encode([(0,0,2,3)]+[(0,0,0,0)]*3)
                        init(tx,seed)
                        st=pos()
                        msg=t.setup+t.finish()+(point(2,n,v)+point(2,n,0))*14+t.begin()
                        tx(msg+b'\x81',1)
                        end=pos()
                        got=tx(t.snap,32)
                        a.writerow([v,n,st,end,int(got[16]==n and got[20]==32)])
                        f.flush()
                    print(idx,v,end,flush=True)
                t.reset(tx)
    finally:t.reset(tx)
if __name__=='__main__':
    h.bench=bench
    h.main()
