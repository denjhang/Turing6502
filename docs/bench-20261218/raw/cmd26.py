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
            if ctrl==RST and active:
                # Diagnostic only: C already input, hold /WR low throughout, no rising edge.
                assert b.dev.write(bytes([0x80,RST,0xf8,0x87]))==4
                time.sleep(.002)
            else:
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


        low=RST
        def observe(ctrl):
            b.pins(ctrl,0,0)
            x=burst(True,ctrl)
            b.pins(ctrl,0,0)
            return sum(v>>7 for v in x),hist(x)
        print('reset',observe(IDLE & ~RST),'idle',observe(IDLE))
        print('slot, address C7 high/512, request C7 high/512, idle C7 high/512, request bytes')
        for i in range(16):
            for ctrl in [RST|CS,RST,RST|WR,RST]: b.pins(ctrl,i)
            a=observe(low)
            for ctrl in [RST,RST|WR,RST]: b.pins(ctrl,16)
            r=observe(low)
            b.pins(RST|CS,0,0)
            z=observe(IDLE)
            print('%X'%i,a[0],r[0],z[0],r[1])
    finally:
        b.pins(IDLE,0,0)
        b.dev.close()
except BaseException:
    try:b.dev.close()
    except:pass
    raise
