"""WSG 017 S11A only. Default is offline. USB replaces 32 bytes of test SRAM."""
import argparse
from time import sleep

FS=4_000_000/168
M=1<<20
def encode(params):
    b=bytearray(32)
    assert len(params)==4
    for i,(k,p,w,v) in enumerate(params):
        if not(0<=p<M and 0<=k<M and 0<=w<8 and 0<=v<16):
            raise ValueError((k,p,w,v))
        for j in range(5):
            b[4*j+i]=((k>>(4*j)&15)<<4)|(p>>(4*j)&15)
        b[20+i]=w*16+v
    b[24:]=bytes.fromhex("55aa00ff12345678")
    return bytes(b)

def decode(b):
    assert len(b)==32
    def field(i,shift):
        return sum(((b[4*j+i]>>shift)&15)<<(4*j) for j in range(5))
    return [(field(i,4),field(i,0),b[20+i]>>4,b[20+i]&15) for i in range(4)]

def chord(vol):
    return [(round(h*M/FS),0,w,vol if i<2 else vol*2//3)
            for i,(h,w) in enumerate(zip((261.6256,329.6276,391.9954,523.2511),(2,1,2,1)))]

def d(x):
    return bytes([0x80,x,255])*32
def c(v=None):
    return bytes([0x82,v or 0,0 if v is None else 255])*32
SAFE=d(128)+c()
def address(a):
    assert 0<=a<32
    return (a&7)|((a&24)<<2)
def put(a,v):
    r=16|address(a)
    return d(128|r)+c(v)+d(r)+d(128|r)+c()+d(128)
def get(a):
    r=8|address(a)
    return c()+d(128)+d(128|r)+d(r)+b'\x83'+d(128|r)+d(128)
def start(wb):
    r=8 if wb else 12
    return SAFE+d(128|r)+d(r)+d(r|16)+b'\x81'
def stop(wb):
    r=8 if wb else 12
    return d(r)*1024+d(128|r)+SAFE+b'\x81'
def compare(seed,result,wb):
    n=(decode(result)[0][1]-decode(seed)[0][1])%M if wb else 0
    want=encode([(k,(p+n*k)%M,w,v) for k,p,w,v in decode(seed)])
    if result!=want:
        raise IOError(f'frames mod 2^20={n} expected {want.hex()} got {result.hex()}')
    return n
def bench(tx,vol=0,seconds=1.5):
    snap=b''.join(get(i) for i in range(32))
    def init(b):
        tx(b''.join(put(i,b[i]) for i in [20,21,22,23,*range(20),*range(24,32)]))
        got=tx(snap,32)
        if got!=b:
            raise IOError(f'init expected {b.hex()} got {got.hex()}')
    def run(wb,delay):
        try:
            tx(start(wb),1)
            sleep(delay)
        finally:
            tx(stop(wb),1)
    seed=encode([(1,M-1,2,0),(0x12345,0x7ffff,0,0),(0x8001,0xfff,7,0),(0xfffff,0,3,0)])
    init(seed)
    print('RAM 32/32 verified',seed.hex())
    for wb,delay in [(False,.02),(True,.031),(True,.11),(True,.23)]:
        run(wb,delay)
        got=tx(snap,32)
        n=compare(seed,got,wb)
        if wb and not n:
            raise IOError('no advance')
        print('WB',int(wb),'frames modulo 1048576',n,got.hex(),flush=True)
        seed=got
    if vol:
        try:
            init(encode(chord(vol)))
            run(True,seconds)
        finally:
            init(encode(chord(0)))
            run(False,.004)
    print('finished, SRAM and host idle')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--s11a-location',type=int)
    p.add_argument('--volume',type=int,choices=range(16),default=0)
    p.add_argument('--seconds',type=float,default=1.5)
    a=p.parse_args()
    if not .1<=a.seconds<=10:
        p.error('seconds 0.1 to 10')
    if a.s11a_location is None:
        print('offline only')
        return
    import ftd2xx as ft
    ds=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    ds=[x for x in ds if x['type']==8 and x['id']==0x04036014 and x['location']==a.s11a_location and not x['flags']&1]
    if len(ds)!=1:
        p.error('need one idle FT232H at the specified USB location')
    dev=ft.open(ds[0]['index'])
    def tx(b,n=0):
        if dev.write(b+b'\x87')!=len(b)+1: raise IOError('short write')
        data=dev.read(n) if n else b''
        if len(data)!=n: raise IOError('short read')
        return data
    try:
        dev.setTimeouts(15000,15000)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        sleep(.05)
        dev.purge()
        if tx(SAFE+b'\xaa',2)!=b'\xfa\xaa': raise IOError('MPSSE sync')
        try: bench(tx,a.volume,a.seconds)
        finally: tx(SAFE+b'\x81',1)
    finally: dev.close()
if __name__=='__main__':main()


