"""Phase5 page 03 only. PC DDS, serial RAM[0] roundtrip, capture on USB PnP."""
import csv, math, sys, time
from pathlib import Path
from ram_check import packet
from audio import frame, send, INPUT, IDLE, d
from capture import capture

FS=512
MASK=(1<<20)-1
TABLE=[128+round(2*math.sin(2*math.pi*i/32)) for i in range(32)]
PLAN=[('mute',0x34567),('tone1',0x34567),('tone2',0x48579),('tone3',0x5a987)]

def play(dev,base):
    with base.with_suffix('.csv').open('x',newline='',encoding='ascii') as log,capture(base.with_suffix('.wav')) as start:
        out=csv.writer(log)
        out.writerow('section n s_before s_after step phase lo1 lo2 mid1 mid2 hi1 hi2 index sample before_cs after_cs'.split())
        def hold():
            if send(dev,frame(128),2)!=bytes([128,128]): raise IOError('midpoint')
        hold()
        time.sleep(.4)
        for section,step in PLAN:
            phase=0
            origin=time.perf_counter()
            for n in range(768):
                now=time.perf_counter()
                if now-start>9.4: raise TimeoutError('capture buffer')
                want=(phase+step)&MASK
                raw=want.to_bytes(3,'little')
                pair=send(dev,b''.join(packet(v,True) for v in raw),6)
                if pair[::2]!=raw or pair[1::2]!=raw: raise IOError((section,n,want,pair))
                phase=int.from_bytes(pair[1::2],'little')
                if phase!=((n+1)*step)&MASK: raise ValueError('phase drift')
                idx=phase>>15
                sample=TABLE[idx]
                a,b=send(dev,packet(sample,True) if section=='mute' else frame(sample),2)
                t=time.perf_counter()
                out.writerow([section,n,now-start,t-start,step,phase,*pair,idx,sample,a,b])
                if a!=sample or b!=sample: raise IOError((section,n,sample,a,b))
                deadline=origin+(n+1)/FS
                while time.perf_counter()<deadline: pass
            print(section,hex(step),FS*step/(1<<20),'Hz target',768/(time.perf_counter()-origin),'samples/s')
            hold()
            time.sleep(.25)

def run():
    import ftd2xx as ft
    ports=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    if len(ports)!=1: raise RuntimeError('bridge count')
    p=ports[0]
    if (p['location'],p['type'],p['id'])!=(26,8,0x04036014) or p['flags']&1: raise RuntimeError(p)
    path=Path(__file__).resolve().parents[1]/'04-原始数据'/('dds-'+str(time.time_ns()))
    dev=ft.open(p['index'])
    try:
        if dev.getDeviceInfo()['description']!=p['description']: raise IOError('device changed')
        dev.setTimeouts(800,800)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        time.sleep(.05)
        dev.setLatencyTimer(2)
        dev.purge()
        try:
            if send(dev,d(IDLE)+INPUT+b'\xaa',2)!=b'\xfa\xaa': raise IOError('sync')
            play(dev,path)
        finally:
            dev.write(d(IDLE)+INPUT+b'\x87')
    finally:
        dev.close()

if __name__=='__main__' and sys.argv[1:]==['--page03-26']: run()
