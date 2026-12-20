"""Only with I2C OFF and D0..D3 unconnected. No external loopback wires."""
import csv
from pathlib import Path
import sys
import time
from probe import low, idle, check, query

def exercise(dev, log):
    check(dev)
    # Check for bridged pins again before enabling simultaneous outputs.
    for i in range(4):
        for bit in (0, 1):
            want = 0xef if bit else (0xef ^ (1 << i))
            got = query(dev, low()*16+(low(i,bit)*16+b'\x81')*32+low()*16, 32)
            if got != bytes([want])*32:
                raise IOError(f'D{i} bit {bit}: not independent, stopped')
    for n in range(100):
        values = list(range(16))
        if n % 2:
            values.reverse()
        data = b''.join((bytes([0x80,0xe0|v,0xff])*12+b'\x81')*2 for v in values)
        reply = query(dev,data+low()*8,32)
        for i,raw in enumerate(reply):
            expected = 0xe0 | values[i//2]
            log.writerow([n,i//2,i%2,f'{expected:02X}',f'{raw:02X}',f'{raw^expected:02X}'])
            if raw != expected:
                raise IOError(f'expected {expected:02X}, got {raw:02X}')
    check(dev)

def main():
    import ftd2xx as ft
    if sys.argv[1:] != ['--off-unwired-26']:
        raise SystemExit('Requires I2C OFF, no wires on D0..3 and location 26.')
    if ft.createDeviceInfoList()!=1:
        raise RuntimeError('require single bridge')
    p=ft.getDeviceInfoDetail(0,update=False)
    if (p['location'],p['type'],p['id'],p['description'])!=(26,8,0x04036014,b'Single RS232-HS') or p['flags']&1:
        raise RuntimeError('device mismatch')
    path=Path(__file__).with_name(f'nibble-{time.time_ns()}.csv')
    dev=ft.open(0)
    try:
        info=dev.getDeviceInfo()
        if any(info[k]!=p[k] for k in ('type','id','description','serial')):
            raise IOError('identity')
        dev.setTimeouts(1500,1500)
        dev.setBitMode(0,2)
        try:
            time.sleep(.05)
            dev.purge()
            dev.setLatencyTimer(2)
            with path.open('x',newline='') as f:
                log=csv.writer(f)
                log.writerow(['round','index','sample','expected','D_hex','xor'])
                exercise(dev,log)
            print(path.name,'3200 reads OK')
        finally:
            dev.write(idle+b'\x87')
    finally:
        dev.close()

if __name__=='__main__':
    main()
