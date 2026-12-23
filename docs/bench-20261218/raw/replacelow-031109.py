# U11-3 must be disconnected; C7=U12-11 DQ1 C6=U9-1 DRIVE# C5=U9-11 MARK C4=U9-4 WB1
import ftd2xx as ft,sys,time
sys.path.insert(0,'.')
from host.wsg10_ft import *
ds=devices()
assert len(ds)==1 and ds[0]['location']==26 and not ds[0]['flags']&1
b=Bench.__new__(Bench)
b.dev=ft.open(ds[0]['index'])
try:
    dev=b.dev.getDeviceInfo()
    print(dev,flush=True)
    assert dev['id']==0x04036014 and dev['type']==8 and dev['serial']==b'' and dev['description']==b'Single RS232-HS'
    b.dev.setTimeouts(1000,1000)
    b.dev.setBitMode(0,0)
    b.dev.setBitMode(0,2)
    time.sleep(.05)
    b.dev.purge()

    from collections import Counter
    try:
        b.pins(IDLE,0,0)

        root=Path('../docs/bench-20261218/raw')
        b.reset()
        b.write(init_regs())
        out=[]
        for k in range(2):
            for val in (0,1,4,5,0):
                b.write([(a,val) for a in WAVE])
                for slot in WAVE:
                    for ctrl,c in [(RST|CS,slot),(RST,slot),(RST|WR,slot),(RST,slot),(RST,16),
                                    (RST|WR,16),(RST,16),(RST|CS,16),(IDLE,16)]:
                        b.pins(ctrl,c)
                    b.pins(IDLE,0,0)
                    b.pins(IDLE,0,0,True)
                    cmd=bytes([131])*128+bytes([0x80,IDLE|RD,248,135])
                    assert b.dev.write(cmd)==len(cmd)
                    x=b.dev.read(128)
                    assert len(x)==128
                    b.pins(IDLE,0,0)
                    out.append(x)
                    print(k,val,slot,Counter(v&5 for v in x),flush=True)
        (root/("replacelow-031109-wave.bin")).write_bytes(b''.join(out))
        b.write(init_regs())
    finally:
        b.pins(IDLE,0,0)
        b.dev.close()
except BaseException:
    try:b.dev.close()
    except:pass
    raise
