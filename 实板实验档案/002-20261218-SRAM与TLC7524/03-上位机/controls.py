"""Sheet 03 control line check. CE# stays high, C remains input. No DAC write."""
import sys,ftd2xx as ft,time,csv
from datetime import datetime
from pathlib import Path
from audio import send,d,INPUT,IDLE
if __name__ != '__main__' or sys.argv[1:]!=['--page03-26'] or not __debug__:
    raise SystemExit('Requires --page03-26')
devices=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
print(datetime.now().astimezone().isoformat(),devices)
assert len(devices)==1
devinfo=devices[0]
assert devinfo['location']==26 and devinfo['type']==8 and devinfo['id']==0x04036014 and not devinfo['flags']&1
dev=ft.open(devinfo['index'])
try:
    assert dev.getDeviceInfo()['description']==devinfo['description']
    dev.setTimeouts(1000,1000)
    dev.setBitMode(0,0)
    dev.setBitMode(0,2)
    time.sleep(.05)
    dev.setLatencyTimer(2)
    dev.purge()
    try:
        if send(dev,d(IDLE)+INPUT+b'\xaa',2)!=b'\xfa\xaa':
            raise IOError("MPSSE sync")
        for x in (0xf0,0xe0,0xf0,0xb0,0xf0):
            assert x & 0x80 and x & 0x50 and x & 0x20
            reply=send(dev,d(x)*4+b'\x81'*32+d(IDLE),32)
            print(hex(x),reply.hex(),flush=True)
            if any(v&0xf0!=x for v in reply):
                raise IOError('Control mismatch')
    finally:
        dev.write(INPUT+d(IDLE)+b'\x87')
finally:
    dev.close()
print('Control port 160/160. CE# HIGH, WE# HIGH. No RAM access or DAC write.')
