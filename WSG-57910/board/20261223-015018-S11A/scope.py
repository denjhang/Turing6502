import host as h
from collections import Counter
import time
def test(tx,*_):
    snap=b''.join(h.get(i) for i in range(32))
    saved=tx(snap,32)
    print("first",saved.hex())
    for wb in (False,True,True,True):
        d=24 if wb else 28
        print("entry",tx(h.start(wb),1).hex())
        try:
            s=tx((b'\x81\x83'*4096),8192)
            time.sleep(.013)
        finally:
            print("exit",tx(h.stop(wb),1).hex())
        after=tx(snap,32)
        print('wb',int(wb),'D',Counter(s[::2]).most_common(6),'C',Counter(s[1::2]).most_common(15), 'different bytes',[(i,a,b) for i,(a,b) in enumerate(zip(saved,after)) if a!=b])
        print("after",after.hex())
        saved=after
h.bench=test
h.main()
