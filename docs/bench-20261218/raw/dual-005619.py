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

        from pathlib import Path
        from datetime import datetime
        prefix=datetime.now().strftime('dual-005619')
        for j in range(8):
            for stage,ctrl in [('reset',IDLE & ~RST),('run',IDLE)]:
                b.pins(ctrl,0,0)
                time.sleep(.05)
                samples=[burst(True,ctrl) for _ in range(16)]
                b.pins(ctrl,0,0)
                x=b''.join(samples)
                name=f'{prefix}-{j}-{stage}'
                with Path(__file__).with_name(name+'.bin').open('xb') as f:f.write(x)
                h=sum(v>>7 for v in x)
                print(name,Counter(v>>6 for v in x),h,round(h/81.92,3),sum((a^z)>>7 for row in samples for a,z in zip(row,row[1:])),hist(x))
    finally:
        b.pins(IDLE,0,0)
        b.dev.close()
except BaseException:
    try:b.dev.close()
    except:pass
    raise
