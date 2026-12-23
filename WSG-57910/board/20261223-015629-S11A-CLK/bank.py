import host as h
from collections import Counter
def test(tx,*_):
    snap=b''.join(h.get(i) for i in range(32))
    saved=tx(snap,32)
    def load(b):
        tx(b''.join(h.put(i,v) for i,v in enumerate(b)))
        assert tx(snap,32)==b
    try:
        for x in (0,255):
            buf=bytearray([x]*32)
            for a in range(32):
                if a not in (0,4):buf[a]=a+0x30 if not 20<=a<24 else (a-20)*16
            load(buf)
            for a in [4,12,20,28,7]:
                r=8|h.address(a)
                try:
                    data=tx(h.SAFE+h.d(128|r)+h.d(r)+b'\x83'+h.d(r|16)*8+b'\x83'*4096,4097)
                finally:
                    tx(h.d(r)*1024+h.d(128|r)+h.SAFE+b'\x81',1)
                print('test',x,'a',a,'entry',data[0], 'bus',[(hex(i),n) for i,n in Counter(data[1:]).most_common(8)])
                assert tx(snap,32)==buf
    finally:load(saved)
h.bench=test
h.main()
