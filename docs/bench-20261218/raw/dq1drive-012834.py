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
        run=datetime.now().strftime('dq1drive-012834')
        def capture(name,ctrl=IDLE):
            samples=[burst(True,ctrl) for _ in range(16)]
            b.pins(ctrl,0,0)
            data=b''.join(samples)
            (root/(run+'-'+name+'.bin')).write_bytes(data)
            print(name,'C4 high',sum((v>>4)&1 for v in data),'/8192, transitions',sum(bool((a^z)&16) for x in samples for a,z in zip(x,x[1:])),hist(data),flush=True)
        capture('before')
        capture('reset',IDLE & ~RST)
        b.reset()
        b.write(init_regs())
        for j in range(2):
            for tag,pat in [('zero',0),('two',65535),('even',21845),('odd',43690),('clear',0)]:
                b.write([(i,((pat>>i)&1)<<1) for i in range(16)])
                capture(str(j)+tag)
        b.write(init_regs())
        capture('final')
    finally:
        b.pins(IDLE,0,0)
        b.dev.close()
except BaseException:
    try:b.dev.close()
    except:pass
    raise
