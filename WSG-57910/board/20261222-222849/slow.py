import sys, time, csv
from pathlib import Path
import ftd2xx as ft
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p.parents[1]))
import seven as s
from time import perf_counter as clock
def tx(b,n=0):
    b+=b'\x87'
    if dev.write(b)!=len(b):raise IOError('short write')
    data=dev.read(n) if n else b''
    if len(data)!=n:raise IOError('short read')
    return data
def burst(name,mask,num,pad=0,v=(0,0,0,0),wr=True,wave=0):
    initial=bytes([wave*32+c for c in range(4)]+list(v))
    assert tx(s.init(initial)+s.snapshot(),8)==initial
    cmd=b''.join(s.slot(c,bool(mask>>c&1),wr)+s.D(s.BASE|c,pad) for c in range(4))
    assert set(cmd[::3])=={128}
    buf=cmd*num+s.snapshot()
    t=clock()
    actual=tx(buf,8)
    dt=clock()-t
    expected=bytes([wave*32+((i+num*(i+4*((mask>>i)&1))*wr)&31) for i in range(4)]+list(v))
    row=[name,mask,num,pad,len(cmd),round(t-start,5),round(dt,5),round(num/dt,2),expected.hex(),actual.hex()]
    w.writerow(row);log.flush()
    print(*row,flush=True)
    if actual!=expected:raise ValueError('burst mismatch')
    return num/dt
assert ft.createDeviceInfoList()==1
d=ft.getDeviceInfoDetail(0,update=False)
assert d['type']==8 and d['id']==0x4036014 and d['location']==26 and not d['flags']&1
dev=ft.open(0)
try:
    dev.setTimeouts(7000,7000);dev.setBitMode(0,0);dev.setBitMode(0,2);time.sleep(.05)
    dev.setLatencyTimer(2);dev.purge()
    assert tx(s.D(104)+s.C()+b'\x8a\x97\x8d\x86\x1d\x00\xaa',2)==b'\xfa\xaa'
    with (p/('bursts-'+str(time.time_ns())+'.csv')).open('x',newline='') as log:
        w=csv.writer(log);w.writerow(['item','mask','frames','pad','bytes_per_frame','start','duration','frames_per_s','expected','actual'])
        start=clock()
        try:
            if '--slow' in sys.argv:
                sys.path.insert(0,str(next(p.parents[2].glob('实板实验档案/014P-*/程序'))))
                from capture import capture
                path=p/('board-'+str(time.time_ns())+'.wav')
                def pair(name,base,x,v):
                    cells=bytes([base,x,0,0,v,(0 if name.startswith('g') else v),0,0])
                    assert tx(s.init(cells)+s.snapshot(),8)==cells
                    cmd=b''.join(s.slot(c,False,False)+s.D(104+c,4958) for c in [0,1])
                    assert set(cmd[::3])=={128}
                    data=cmd*68+s.snapshot()
                    t=clock(); got=tx(data,8);dt=clock()-t
                    row=[name,v,68,4958,len(cmd),round(t-start,5),round(dt,5),round(68/dt,2),cells.hex(),got.hex()]
                    print(*row,flush=True);w.writerow(row);log.flush();assert got==cells
                with capture(path) as start:


                    for code in [15,14,13,12,10,8,7,6,5,4,3,2,1,0,15]:
                        pair('w'+str(code),95,65+2*code,1)
                        tx(s.silence()+b'\x81',1);time.sleep(.035)
                    time.sleep(.22)
                sys.exit()
        finally:
            tx(s.silence()+b'\x81',1)
finally:
    dev.close()

