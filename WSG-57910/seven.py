"""015D3 → S7. Offline unless --s7-location is supplied. No PC audio."""
from pathlib import Path
from time import time_ns, sleep
import csv
import argparse

BASE = 0x68  # U6 disabled, WE#/OE# high
def D(x,n=3):return bytes([0x80,x,255])*n
def C(v=0,m=0):return bytes([0x82,v,m])*3
def select(i):
    if not 0<=i<8:raise ValueError(i)
    return BASE | (i&3) | ((i&4)<<5)

def store(i,val):
    b=select(i)
    return D(b)+C(val,255)+D(b^32)+D(b)+C()

def snapshot():
    return b''.join(D(select(i))+D(select(i)^64)+b'\x83'+D(select(i)) for i in range(8))

def slot(c,high=True,write=True):
    if c not in range(4):raise ValueError(c)
    b=select(c)
    # SRAM phase → U3 → 015D wave table.
    load=D(b)+D(b^64)+D((b^64)|16)+D(b^64)+D(b)
    # SRAM volume → U5 low nibble, U4 → U5 high nibble.
    v=b|128
    out=D(v)+D(v^64)+D((v^64)|4)+D(v|4)
    # D2 can fall without retriggering U5. D3 enables 012 ROM only now.
    hold=b|(4 if high else 0)
    a=hold^8
    return load+out+D(hold)+D(a)+D(a^32 if write else a)+D(a)+D(hold)

def frame(mask=15,write=True):
    return b''.join(slot(c,bool(mask>>c&1),write) for c in range(4))

def init(cells):
    if len(cells)!=8 or any(x>15 for x in cells[4:]):raise ValueError
    return D(BASE)+C()+b''.join(store(i,cells[i]) for i in (4,5,6,7,0,1,2,3))

def silence():
    return D(BASE)+C()+store(4,0)+slot(0,write=False)+D(BASE)

def run(exchange,record):
    code=frame()
    for preset in (0,1):
        cells=[(c+4*preset)*32+(28+c if not preset else c) for c in range(4)]+[15,11,7,3]
        for t,payload in [(-1,init(cells)),(0,frame(write=False))]+[(t,code) for t in range(1,65)]:
            data=exchange(payload+snapshot(),8)
            if t>0:
                for c in range(4):
                    cells[c]=(cells[c]&224)|((cells[c]+4+c)&31)
            record([preset,t,bytes(cells).hex(),bytes(data).hex()])
            if list(data)!=cells:raise IOError(f'RAM mismatch preset={preset}, frame={t}')
    return 132

def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--list',action='store_true')
    g.add_argument('--s7-location',type=int,help='Only for S7 modified U2. Overwrites SRAM 0..7.')
    a=p.parse_args()
    import ftd2xx as ft
    ports=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    if a.list:
        for item in ports:print(item)
        return
    hits=[x for x in ports if x['location']==a.s7_location and x['type']==8 and x['id']==0x04036014 and not x['flags']&1]
    if len(hits)!=1:p.error('Select one idle FT232H')
    x=hits[0]
    dev=ft.open(x['index'])
    def exchange(code,n):
        buf=code+b'\x87'
        if dev.write(buf)!=len(buf):raise IOError('short write')
        data=dev.read(n) if n else b''
        if len(data)!=n:raise IOError('short read')
        return data
    try:
        info=dev.getDeviceInfo()
        if any(x[k]!=info[k] for k in ('type','id','serial','description')):raise IOError('device changed')
        dev.setTimeouts(2500,2500)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        sleep(.05)
        dev.purge()
        if exchange(D(BASE)+C()+b'\xaa',2)!=b'\xfa\xaa':raise IOError('sync')
        path=Path(__file__).with_name(f'S7-board-{time_ns()}.csv')
        with path.open('x',encoding='ascii',newline='') as f:
            print(path)
            w=csv.writer(f)
            w.writerow(['preset','frame','expected','actual'])
            try:
                run(exchange,w.writerow)
            finally:
                exchange(silence(),0)
            print('PASS 132 SRAM snapshots. Analog output not measured.')
    finally:
        dev.close()

if __name__=='__main__':main()
