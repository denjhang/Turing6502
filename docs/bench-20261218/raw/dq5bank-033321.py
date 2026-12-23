# U11-3 must be disconnected; C7=U12-7 DQ5 C6=U9-1 DRIVE# C5=U9-11 MARK C4=U8-14 WB1 isolated from grounded U9-4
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

        def burst(active,ctrl=IDLE):
            b.pins(ctrl,0,0,active)
            cmd=bytes([0x83])*512+b'\x87'
            assert b.dev.write(cmd)==len(cmd)
            x=b.dev.read(512)
            assert len(x)==512
            return x
        def hist(x):
            return ' '.join('%02X=%d'%(k,v) for k,v in Counter(x).most_common(6))
        def snap():
            x=burst(True)
            b.pins(IDLE,0,0)
            return hist(x)


        from datetime import datetime
        root=Path('../docs/bench-20261218/raw')
        run=datetime.now().strftime('dq5bank-033321')
        def capture(name,ctrl=IDLE):
            samples=[burst(True,ctrl) for _ in range(16)]
            b.pins(ctrl,0,0)
            data=b''.join(samples)
            (root/(run+'-'+name+'.bin')).write_bytes(data)
            print(name,'C4 high',sum((v>>4)&1 for v in data),'/8192, transitions',sum(bool((a^z)&16) for x in samples for a,z in zip(x,x[1:])),hist(data),flush=True)
        b.reset()
        b.write(init_regs())
        for addr in (0,):
            for mode in ('live',):
                rows=[]
                for j in range(12):
                    val=(0,2,2,0)[j%4]
                    b.write([(k,val) for k in range(16,32) if k not in VOLUME])
                    # no low-nibble write after frequency
                    val=0  # same deselected idle C1 for both patterns
                    b.pins(IDLE,val)
                    ctrl=IDLE if mode=='live' else IDLE & ~RST
                    b.pins(ctrl,val)
                    b.pins(IDLE,0,2)
                    pre=bytes([0x80,IDLE,248,0x83,135])
                    assert b.dev.write(pre)==len(pre)
                    assert b.dev.read(1)[0]&2==0
                    time.sleep(0.002)
                    cmd=bytes([131])*512+bytes([0x80,IDLE|RD,248,135])
                    assert b.dev.write(cmd)==len(cmd)
                    x=b.dev.read(512)
                    assert len(x)==512 and all(v&2==0 for v in x)
                    rows.append(x)
                    b.pins(IDLE,0,0)
                (root/(run+'-'+mode+str(addr)+'.bin')).write_bytes(b''.join(rows))
        b.write(init_regs())
    finally:
        b.pins(IDLE,0,0)
        b.dev.close()
except BaseException:
    try:b.dev.close()
    except:pass
    raise
