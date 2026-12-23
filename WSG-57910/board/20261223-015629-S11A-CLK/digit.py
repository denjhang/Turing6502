import host as h
from collections import Counter
import time
def test(tx,*_):
    snap=b''.join(h.get(i) for i in range(32))
    saved=tx(snap,32)
    def load(b):
        tx(b''.join(h.put(i,v) for i,v in enumerate(b)))
        assert tx(snap,32)==b
    try:
        for k,p in [(0x11111,0),(0x00001,0),(0x00010,0),(0x00100,0),(0x00111,0x12345),(0xfedcb,0x6789a)]:
            init=h.encode([(k,p,2,0),(0x11111,0x55555,1,0),(0x11111,0xaaaaa,0,0),(0x11111,0xfffff,3,0)])
            load(init)
            print('seed',init.hex())
            for wb in [False,True]:
                try:
                    tx(h.start(wb),1)
                    buf=tx(b'\x83'*3072,3072)
                    time.sleep(.0043)
                finally: tx(h.stop(wb),1)
                got=tx(snap,32)
                print('wb',int(wb),'bus',[(hex(i),n) for i,n in Counter(buf).most_common(5)], 'changed',[(i,hex(x),hex(y)) for i,(x,y) in enumerate(zip(init,got)) if x!=y])
                if not wb:assert got==init
                assert got[20:]==init[20:]
    finally:load(saved)
h.bench=test
h.main()
