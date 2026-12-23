"""015D hardware-only loop. Keep exactly one voice per slot, preserve both SRAM reads."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import os
import time
import numpy as np
from play import D, C, release, slot, audit, root, bus, FS
from loop import prepare, duration, stop

def pack(parts):
    lut=np.zeros((96,16,86),'u1')
    for x in range(64,96):
        for v in range(16):
            lut[x,v]=np.frombuffer(audit('sync',x,v,slot('sync',x,v)),'u1')
    packets=[]
    n=FS//parts
    assert n*parts==FS and n%4==0
    for j in range(duration):
        phase,cmd=prepare(j,lut)
        assert len(phase)==FS and len(cmd)==FS*86+1 and cmd[-1]==135
        for i in range(0,FS,n):
            # Only change packet boundaries, never the order of GPIO commands.
            tx=cmd[i*86:(i+n)*86]+b'\x87'
            rx=np.repeat(np.frombuffer(phase[i:i+n],'u1'),2).tobytes()
            packets.append((tx,rx))
    return packets,lut[80,0].tobytes()

def stream(dev,packets,folder,begin,limit=None):
    # One write in flight while the previous reply is checked in order.
    # Queue reads only after the corresponding FT_Write succeeds.
    def check(index,expected,t0,t1,gap):
        data=dev.read(len(expected))
        if data!=expected:
            (folder/'failed.bin').write_bytes(data)
            raise IOError(f'SRAM mismatch at packet {index}, received {len(data)}')
        part=index%len(packets)
        cycle=index//len(packets)+1
        if part%40==0 or part==len(packets)-1:
            print(time.strftime('%H:%M:%S'), 'cycle',cycle,'packet',part+1,'of',len(packets),'SRAM OK',flush=True)
        log.write(f'{index},{t0:.7f},{t1:.7f},{gap*1000:.4f},{len(expected)}\n')
        if index%4==0:log.flush()
    with (folder/'timing.csv').open('w') as log, ThreadPoolExecutor(max_workers=1) as pool:
        log.write('packet,tx_start,tx_end,host_gap_ms,checked_bytes\n')
        prior=None
        prev=None
        i=begin
        while not stop.exists() and (limit is None or i<begin+limit):
            cmd,rx=packets[i%len(packets)]
            if prior and prior.done():prior.result()
            ts=time.perf_counter()
            if dev.write(cmd)!=len(cmd):raise IOError('short write')
            te=time.perf_counter()
            if prior:prior.result()
            prior=pool.submit(check,i,rx,ts,te,ts-prev if prev else 0)
            prev=te
            i+=1
        if prior:prior.result()

def run(packets,mute,begin):
    import ftd2xx as ft
    target,=[t for t in (ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList()))
             if t['location']==26 and t['id']==0x04036014 and t['type']==8 and not t['flags']&1]
    folder=root/'连续演奏'/str(time.time_ns())
    folder.mkdir(parents=True)
    print('BWV846 015D stream',os.getpid(),folder,flush=True)
    settle=D(236)*8
    def quiet():
        if bus.send(dev,mute+settle+b'\x81',3)!=bytes([80,80,236]):
            raise IOError('midpoint / idle check')
    dev=ft.open(target['index'])
    try:
        if any(dev.getDeviceInfo()[key]!=target[key] for key in ('id','type','serial','description')):
            raise IOError('device changed')
        dev.setTimeouts(7000,7000)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        time.sleep(.05)
        dev.setLatencyTimer(2)
        dev.purge()
        if bus.send(dev,release+D(232)*8+b'\x8a\x97\x8d\x86\x1d\x00\xaa',2)!=b'\xfa\xaa':
            raise IOError('MPSSE sync')
        old=bus.send(dev,D(104)*8+D(40)*8+b'\x83'*8+D(104)*8+D(232)*8,8)
        if len(set(old))!=1:raise IOError('RAM unstable')
        (folder/'initial.bin').write_bytes(old[:1])
        try:
            quiet()
            time.sleep(.65)
            stream(dev,packets,folder,begin)
        finally:
            dev.purge()
            quiet()
            def t(d):return D(d|4)*8
            restore=t(232)+C(old[0])+t(104)+t(72)+t(104)+t(232)+release+t(104)+t(40)+b'\x83'+t(104)+settle
            check=bus.send(dev,restore,1)
            (folder/'restore.txt').write_text(f'{old[0]:02X} -> {check.hex()}')
            if check!=old[:1]:raise IOError('RAM restore')
    finally:
        try:dev.write(release+settle+b'\x87')
        finally:dev.close()
    print('Muted, RAM restored, device closed',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--wired-26',action='store_true')
    parser.add_argument('--start',type=int,default=0,choices=range(duration))
    parser.add_argument('--parts',type=int,choices=(1,2,4,8),default=4)
    parser.add_argument('--standby',action='store_true')
    args=parser.parse_args()
    if not __debug__: raise RuntimeError('assertions required')
    packets,mute=pack(args.parts)
    print('READY',len(packets),'packets',sum(len(x)+len(y) for x,y in packets),'bytes',flush=True)
    if args.wired_26:
        if args.standby:
            go=root/('start-'+str(os.getpid())+'.flag')
            end=time.monotonic()+180
            while not go.exists():
                if time.monotonic()>end: raise TimeoutError('handover cancelled')
                time.sleep(.05)
            args.start=int(go.read_text().strip())
            if not 0<=args.start<duration: raise ValueError('start')
        if not stop.exists():run(packets,mute,args.start*args.parts)
