import sys,time,ftd2xx as ft
from pathlib import Path
sys.path.insert(0,str(Path('Phase5/SRAM').resolve()))
import ram
d=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
print(d,flush=True)
assert len(d)==1 and d[0]['location']==26 and d[0]['type']==8 and d[0]['id']==0x04036014 and not d[0]['flags']&1
dev=ft.open(d[0]['index'])
try:
    dev.setTimeouts(1000,1000)
    dev.setBitMode(0,0)
    dev.setBitMode(0,2)
    time.sleep(.05)
    dev.setLatencyTimer(2)
    dev.purge()
    b=ram.Bus(dev)
    try:
        b.start()
        for level in [0xe0,0xf0,0xe0]:
            r=b.send(ram.pins(level)*4+b'\x81'*16,16)
            print('idle',hex(level),r.hex())
            assert all(x&0xf0==level for x in r)
    finally:
        b.release()
finally:
    dev.close()
