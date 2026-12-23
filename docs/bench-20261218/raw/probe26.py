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

        for j in range(3):
            b.reset()
            b.write(init_regs())
            print('clear',j,b.dump().hex(' '))
            for x in [0,5,10,7,0]:
                b.write([(5,x)])
                print('slot5 want',x,'got',bytes(b.read_byte(i) for i in [5,5,0,5,10,15,5]).hex(' '))
            print('all',b.dump().hex(' '))
    finally:
        b.close()
except BaseException:
    try:b.dev.close()
    except:pass
    raise
