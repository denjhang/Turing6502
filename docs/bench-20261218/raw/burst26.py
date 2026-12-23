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
        print('released',hist(burst(False)))
        print('held',snap())
        b.reset()
        b.write(init_regs())
        for x in (0,5,2,7,0):
            b.write([(5,x)])
            print('before request',x,snap())
            for i in [5,10,5]:
                try: val='%02X'%b.read_byte(i)
                except IOError as e:
                    if 'Unstable slot' not in str(e):raise
                    val=str(e)
                print('slot',i,val,'held',snap())
        print('released',hist(burst(False)))
    finally:
        b.pins(IDLE,0,0)
        b.dev.close()
except BaseException:
    try:b.dev.close()
    except:pass
    raise
