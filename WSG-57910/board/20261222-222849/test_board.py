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
            if '--probe' in sys.argv or '--fast' in sys.argv or '--alias' in sys.argv:
                sys.path.insert(0,str(next(p.parents[2].glob('实板实验档案/014P-*/程序'))))
                from capture import capture
                path=p/('board-'+str(time.time_ns())+'.wav')
                def pair(name,base,x,v):
                    cells=bytes([base,x,0,0,v,v,0,0])
                    assert tx(s.init(cells)+s.snapshot(),8)==cells
                    cmd=b''.join(s.slot(c,False,False)+s.D(104+c,969) for c in [0,1])
                    assert set(cmd[::3])=={128}
                    data=cmd*340+s.snapshot()
                    t=clock(); got=tx(data,8);dt=clock()-t
                    row=[name,v,340,969,len(cmd),round(t-start,5),round(dt,5),round(340/dt,2),cells.hex(),got.hex()]
                    print(*row,flush=True);w.writerow(row);log.flush();assert got==cells
                with capture(path) as start:
                    if '--alias' in sys.argv:
                        rom=(p.parents[1]/'ROM-TEST/U4_7_015D.bin').read_bytes()
                        for wave,lo,hi in [(0,0,15),(1,0,15),(2,0,15),(3,0,15),(4,0,15),(0,0,4),(1,0,4),(2,0,4),(3,0,4),(2,4,8)]:
                            seg=rom[wave*32:wave*32+32]
                            if lo not in seg or hi not in seg:continue
                            pair(f'w{wave}_{lo}_{hi}',32*wave+seg.index(lo),32*wave+seg.index(hi),1)
                            tx(s.silence()+b'\x81',1);time.sleep(.035)
                    elif '--probe' in sys.argv:
                        for code in [0,1,2,4,8,15,4,8,15]:
                            pair('w'+str(code),64,64+code*2,1)
                            tx(s.silence()+b'\x81',1);time.sleep(.035)
                        for vol in []:
                            pair('v'+str(vol),78,80,vol)
                            tx(s.silence()+b'\x81',1);time.sleep(.035)
                    else:
                        for name,vol in [('quiet',[0]*4),('ch1',[0,2,0,0]),('ch2',[0,0,2,0]),('ch3',[0,0,0,2]),('ch0',[2,0,0,0]),('chord',[1,3,2,1]),('reverse',[3,1,1,2])]:
                            burst(name,1,8203,0,vol)
                            tx(s.silence()+b'\x81',1);time.sleep(.08)
                    time.sleep(.22)
                sys.exit()
            if '--sound' in sys.argv:
                sys.path.insert(0,str(next(p.parents[2].glob('实板实验档案/014P-*/程序'))))
                from capture import capture
                path=p/('board-'+str(time.time_ns())+'.wav')
                with capture(path) as start:
                    for name,vol in [('quiet',[0]*4),('ch0',[15,0,0,0]),('ch1',[0,15,0,0]),('ch2',[0,0,15,0]),('ch3',[0,0,0,15]),('all',[15,11,7,3]),('reverse',[3,7,11,15])]:
                        burst(name,15,3587 if name not in ('reverse','all') else 7109,215,vol)
                        tx(s.silence()+b'\x81',1)
                        time.sleep(.16)
                    time.sleep(.2)
                sys.exit()
            burst('inhibit',15,77,wr=False)
            for m in range(16):burst('mask',m,65+2*m)
            rate=burst('speed',15,4093)
            burst('speed2',15,2049,128)
        finally:
            tx(s.silence()+b'\x81',1)
finally:
    dev.close()

