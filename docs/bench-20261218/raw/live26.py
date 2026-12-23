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
    b.pins(IDLE & ~RST,0,0)
    b.reset()
    try:
        b.write(init_regs())
        print('zero',b.dump().hex(' '),flush=True)
        verify(b)
    finally:
        b.close()
except BaseException:
    try:b.dev.close()
    except:pass
    raise
