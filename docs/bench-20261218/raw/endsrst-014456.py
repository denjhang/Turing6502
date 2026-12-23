# C7=U7.12 DQ1, C6=OE#, C5=WE#, C4=U12.11 DQ1. U11.3 must be disconnected.
# Only with U11 pin 3 physically disconnected!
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
        rows=[]
        for j in range(16):
            ctrl=IDLE & ~RST
            b.pins(ctrl,0,0)
            time.sleep(.005)
            b.pins(ctrl,0,0,True)
            cmd=bytes([0x83]*128+[0x80,IDLE,248]+[0x83]*384+[0x80,IDLE|RD,248,135])
            assert b.dev.write(cmd)==len(cmd)
            x=b.dev.read(512)
            assert len(x)==512
            rows.append(x)
            b.pins(IDLE,0,0)
        (root/("endsrst-014456-release.bin")).write_bytes(b''.join(rows))
        b.write(init_regs())
    finally:
        b.pins(IDLE,0,0)
        b.dev.close()
except BaseException:
    try:b.dev.close()
    except:pass
    raise
