from collections import Counter
import host as h
def test(tx,*_):
    snap=b''.join(h.get(i) for i in range(32))
    original=tx(snap,32)
    pat=bytes([0x80+i if not 20<=i<24 else (i-20)*16 for i in range(32)])
    def load(data):
        tx(b''.join(h.put(i,v) for i,v in enumerate(data)))
        got=tx(snap,32)
        print('init',got.hex())
        assert got==data
    load(pat)
    try:
        for a in [0,4,8,16,24,31,1,2,3,7]:
            r=8|h.address(a)
            try:
                data=tx(h.SAFE+h.d(128|r)+h.d(r)+b'\x83'+h.d(r|16)+(b'\x83'*2048),2049)
            finally:
                tx(h.d(r)*1024+h.d(128|r)+h.SAFE+b'\x81',1)
            print('entry',a,hex(data[0]),'loop',[(hex(k),n) for k,n in Counter(data[1:]).most_common(8)])
            out=tx(snap,32)
            if out!=pat:
                print('changed',out.hex())
                break
    finally:
        load(original)
h.bench=test
h.main()
