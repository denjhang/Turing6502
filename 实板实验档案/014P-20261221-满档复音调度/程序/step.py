"""实验 012。只用于 U6 STEP0-7、D0..2 接 U6 27/26/23、I2C OFF 的板。"""
from pathlib import Path
import csv, time, argparse

IDLE, READ, CLOCK, NEXT, SETUP, WRITE = 0xE8, 0x28, 0x38, 0xE0, 0x60, 0x40
C_INPUT = b'\x82\x00\x00'
def state(bits, step):
    if bits not in (IDLE, READ, CLOCK, NEXT, SETUP, WRITE) or not 0<=step<=7:
        raise ValueError((bits,step))
    return bytes([0x80,bits|step,0xff])*8

def send(dev,payload,n):
    packet=payload+b'\x87'
    if dev.write(packet)!=len(packet):raise IOError('short write')
    data=dev.read(n)
    if len(data)!=n:raise IOError('short read')
    return data

def advance(x,s):
    return (x & 224) | ((x+s)%32)

def run(dev,steps,record):
    x=None
    def check(s,k):
        d=send(dev,state(IDLE,s)+b'\x81',1)[0]
        record([time.monotonic_ns(),k,s,'idle_D',f'{IDLE|s:02X}',f'{d:02X}',''])
        if d!=(IDLE|s): raise IOError(f'Control mismatch {d:02X}, expected {IDLE|s:02X}')
    def probe(s,k,name,pre,value,post,expected):
        seq=(IDLE,*pre,value,value,*post,IDLE)
        payload=b''.join(state(b,s)+(b'\x83' if idx in (1+len(pre),2+len(pre)) else b'') for idx,b in enumerate(seq))
        a,b=send(dev,payload,2)
        record([time.monotonic_ns(),k,s,name,'' if expected is None else f'{expected:02X}',f'{a:02X}',f'{b:02X}'])
        if a!=b or (expected is not None and a!=expected):
            raise ValueError(f'k={k} step={s} {name} expected {expected!r}, read {a:02X}/{b:02X}')
        return a
    def negative(s,k,prev):
        check(s,k)
        old=probe(s,k,'ram_latch',(),READ,(CLOCK,READ),prev)
        probe(s,k,'rom_no_write',(NEXT,SETUP),SETUP,(NEXT,),advance(old,s))
        probe(s,k,'ram_unchanged',(),READ,(),old)
        return old
    # Start with the previously verified increment. Do not pulse WE until all 8 codes pass.
    for s in (1,0,2,4,3,5,6,7):
        x=negative(s,-1,x)
    print(f'8 inhibited controls passed, initial RAM {x:02X}')
    for k,s in enumerate(steps):
        x=negative(s,k,x)
        x=advance(x,s)
        probe(s,k,'rom_write',(NEXT,SETUP,WRITE),SETUP,(NEXT,),x)
        probe(s,k,'ram_after',(),READ,(),x)
    print(f'{len(steps)} writes verified, final RAM {x:02X}')
    return x

def sequence(mode):
    # Each sweep advances by 33 modulo 32. The next sweep starts one point later.
    return [0,1,2,3,4,5,6,7,5]*dict(probe=0,sweep=1,full=32)[mode]

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    g=ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--list',action='store_true')
    g.add_argument('--step-location',type=int)
    ap.add_argument('--mode',choices=('probe','sweep','full'),default='probe')
    a=ap.parse_args()
    import ftd2xx as ft
    ports=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    if a.list:
        for port in ports:print(port)
        return
    matches=[p for p in ports if p['type']==8 and p['id']==0x04036014 and p['location']==a.step_location and not p['flags']&1]
    if len(matches)!=1:ap.error('Select one idle FT232H by location')
    target=matches[0]
    steps=sequence(a.mode)
    path=Path(__file__).with_name(f'step-{a.mode}-{time.time_ns()}.csv')
    dev=ft.open(target['index'])
    try:
        if any(dev.getDeviceInfo()[key]!=target[key] for key in ('type','id','description','serial')):
            raise RuntimeError('FT232H changed')
        dev.setTimeouts(2500,2500)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        try:
            time.sleep(.05)
            dev.setLatencyTimer(2)
            dev.purge()
            if send(dev,C_INPUT+state(IDLE,0)+b'\xaa',2)!=b'\xfa\xaa':raise IOError('MPSSE sync')
            with path.open('x',encoding='ascii',newline='') as f:
                print(path)
                w=csv.writer(f)
                w.writerow(['monotonic_ns','k','step','stage','expected','read1','read2'])
                def log(row):
                    w.writerow(row)
                    f.flush()
                run(dev,steps,log)
        finally:
            dev.write(C_INPUT+state(IDLE,0)+b'\x87')
    finally:
        dev.close()
if __name__=='__main__':main()
