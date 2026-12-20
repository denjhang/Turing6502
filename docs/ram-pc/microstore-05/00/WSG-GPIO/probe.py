"""FT232H D0..3, WaveROM or Writeback idle only. No C outputs, EEPROM or SPI."""
import argparse,csv,time
from pathlib import Path

def low(pin=None,bit=0):
    mask=0 if pin is None else 1<<pin
    if mask not in (0,1,2,4,8) or bit not in (0,1): raise ValueError('mode')
    return bytes((0x80,0xe0 | (mask if bit else 0),0xf0 | mask))

idle=b'\x82\x00\x00'+low()
def query(dev,data,n):
    if dev.write(data+b'\x87')!=len(data)+1:raise IOError('short write')
    reply=dev.read(n)
    if len(reply)!=n:raise IOError('short read')
    return reply

def check(dev):
    if query(dev,idle+b'\x85\xaa',2)!=b'\xfa\xaa':raise IOError('MPSSE sync')
    raw=query(dev,low()*8+b'\x81',1)[0]
    if raw&240!=224:raise IOError(f'control D7..4 not idle: {raw:02X}')
    print('idle',hex(raw))

def test(dev,log,link):
    for i in range(4):
        other=(i^1) if link else i
        counts=[[0,0] for _ in range(4)]
        for n in range(100):
            bits=[0,1,1,0,1,0]
            packet=low()*4+b''.join(low(i,v)*12+b'\x81'+low(i,v)*12+b'\x81' for v in bits)+low()*4
            result=query(dev,packet,2*len(bits))
            for j,raw in enumerate(result):
                v=bits[j//2]
                log.writerow([i,other,n,j,v,f'{raw:02X}',(raw>>i)&1,(raw>>other)&1])
                if raw&240!=224:raise IOError(f'unexpected control {raw:02X}')
                for k in range(4): counts[k][v]+=((raw>>k)&1)==v
        print(f'D{i}, matching 0/1 by D0..3 (600 each):',counts)

if __name__=='__main__':
    import ftd2xx as ft
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['single','pairs01-23'])
    args=parser.parse_args()
    ports=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    if len(ports)!=1: raise RuntimeError('require one FT232H')
    p=ports[0]
    if (p['location'],p['type'],p['id'],p['description'])!=(26,8,0x04036014,b'Single RS232-HS') or p['flags']&1:
        raise RuntimeError('device mismatch')
    path=Path(__file__).with_name(f'{args.mode}-{time.time_ns()}.csv')
    dev=ft.open(p['index'])
    try:
        if any(dev.getDeviceInfo()[k]!=p[k] for k in ['description','type','id','serial']):raise IOError('identity')
        dev.setTimeouts(1500,1500)
        dev.setBitMode(0,2)
        try:
            time.sleep(.05)
            dev.purge()
            dev.setLatencyTimer(2)
            check(dev)
            with path.open('x',newline='') as f:
                print(path.name)
                log=csv.writer(f)
                log.writerow(['drive','sense','round','read_index','bit','D_hex','self','sense_value'])
                test(dev,log,args.mode!='single')
            check(dev)
        finally:dev.write(idle+b'\x87')
    finally:dev.close()
