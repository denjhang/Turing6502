import time
import host as h,timed as t
def check(tx,*args):
    t.check_rom()
    t.reset(tx)
    try:
        before=time.perf_counter()
        assert tx(t.setup+t.wait(3000)+b'\x81',1)==b'\x80'
        print('idle timer 200ms',time.perf_counter()-before)
        assert .18<time.perf_counter()-before<.45
        for j in range(5):
            seed=h.encode([(1,0,0,0),(4179,0x76543,2,0),(23050,100,0,0),(25001,10101,2,0)])
            tx(b''.join(h.put(i,v) for i,v in enumerate(seed)))
            assert tx(t.snap,32)==seed
            before=time.perf_counter()
            assert tx(t.finish()+t.wait(3000)+t.begin()+b'\x81',1)==bytes([128])
            end=time.perf_counter()
            got=tx(t.snap,32)
            n=h.compare(seed,got,True)
            print('ms',round((end-before)*1e3,3),'frames',n,'board ms',round(n*1000/h.FS,3),flush=True)
            assert 4650<n<4900
    finally:t.reset(tx)
h.bench=check
h.main()
