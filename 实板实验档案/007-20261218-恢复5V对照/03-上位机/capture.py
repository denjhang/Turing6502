"""Page 03 only. Capture the designated USB PnP endpoint and log GPIO reads.
No default microphone fallback. Direct mode inhibits SRAM. RAM mode uses audio.frame.
"""
import ctypes as c
from contextlib import contextmanager
from datetime import datetime
import time, csv, sys, wave
from pathlib import Path
import audio

class Format(c.Structure):
    _pack_=1
    _fields_=[("tag",c.c_ushort),("channels",c.c_ushort),("rate",c.c_uint),
              ("avg",c.c_uint),("align",c.c_ushort),("bits",c.c_ushort),("ext",c.c_ushort)]
class Header(c.Structure):
    _fields_=[("data",c.c_void_p),("size",c.c_uint),("used",c.c_uint),("user",c.c_size_t),
              ("flags",c.c_uint),("loops",c.c_uint),("next",c.c_void_p),("reserved",c.c_size_t)]
def ok(rc):
    if rc: raise OSError("waveIn error "+str(rc))
@contextmanager
def capture(path):
    mm=c.WinDLL("winmm")
    names={}
    for i in range(mm.waveInGetNumDevs()):
        caps=c.create_string_buffer(80)
        ok(mm.waveInGetDevCapsW(i,caps,80))
        name=c.wstring_at(c.addressof(caps)+8)
        if __import__('re').search(r'\((?:\d+- )?USB PnP Audio Device\)$',name):
            names[i]=name
    if len(names)!=1: raise RuntimeError(names)
    i,name=next(iter(names.items()))
    print(datetime.now().astimezone().isoformat(),i,name,flush=True)
    h=c.c_void_p()
    fmt=Format(1,2,48000,192000,4,16,0)
    raw=c.create_string_buffer(fmt.avg*10)
    hdr=Header(c.addressof(raw),len(raw))
    args=(h,c.byref(hdr),c.sizeof(hdr))
    ok(mm.waveInOpen(c.byref(h),i,c.byref(fmt),0,0,0))
    try:
        ok(mm.waveInPrepareHeader(*args))
        try:
            ok(mm.waveInAddBuffer(*args))
            try:
                ok(mm.waveInStart(h))
                yield time.perf_counter()
            finally:
                mm.waveInStop(h)
                mm.waveInReset(h)
        finally:
            mm.waveInUnprepareHeader(*args)
    finally:
        mm.waveInClose(h)
        with wave.open(str(path),'wb') as wav:
            wav.setparams((2,2,48000,0,'NONE','not compressed'))
            wav.writeframes(raw.raw[:hdr.used])
        print('captured',hdr.used/192000,'s',path)
def direct(code,write=True):
    # D7 CE# remains high, D5 WE# remains high. C drives DQ.
    d=audio.d
    return (d(0xf0)*2+bytes([0x82,code,255])+d(0xb0)*8+b'\x83'
            +d(0xa0 if write else 0xb0)*4+d(0xb0)*4+b'\x83'+d(0xf0)*2+audio.INPUT)

def main(mode):
    import ftd2xx as ft
    devices=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    if len(devices)!=1: raise RuntimeError('ambiguous bridge')
    item=devices[0]
    if (item['location'],item['type'],item['id'])!=(26,8,0x04036014) or item['flags']&1:
        raise RuntimeError('wrong bridge')
    base=Path(__file__).resolve().parents[1]/'04-原始数据'/(mode+'-'+str(time.time_ns()))
    print(base,flush=True)
    dev=ft.open(item['index'])
    try:
        if dev.getDeviceInfo()['description']!=item['description']:raise IOError('FTDI changed')
        dev.setTimeouts(800,800)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        time.sleep(.05)
        dev.setLatencyTimer(2)
        dev.purge()
        try:
            if audio.send(dev,audio.d(240)+audio.INPUT+b'\xaa',2)!=b'\xfa\xaa':
                raise IOError('MPSSE sync')
            with base.with_suffix('.csv').open('x',encoding='ascii',newline='') as f, capture(base.with_suffix('.wav')) as start:
                log=csv.writer(f)
                log.writerow(['phase','s_before','s_after','code','C_before','C_after'])
                def put(tag,v,write=True):
                    if mode=='direct':
                        packet=direct(v,write)
                    else:
                        packet=audio.frame(v)
                        if not write:packet=packet.replace(audio.d(32),audio.d(48))
                    t=time.perf_counter()
                    a,b=audio.send(dev,packet,2)
                    log.writerow((tag,t-start,time.perf_counter()-start,v,a,b))
                    if a!=v or b!=v: raise IOError((tag,v,a,b))
                put('init',128)
                time.sleep(.55)
                for tag,hz,sec,wr in [('control',125,1,False),('low',125,1.6,True),('high',250,1.6,True)]:
                    deadline=time.perf_counter()
                    for k in range(round(2*hz*sec)):
                        put(tag,130 if k%2==0 else 126,wr)
                        deadline+=0.5/hz
                        if deadline<time.perf_counter(): deadline=time.perf_counter()
                        while time.perf_counter()<deadline: pass
                    put('hold',128)
                    time.sleep(.35)
        finally:
            dev.write(audio.INPUT+audio.d(240)+b'\x87')
    finally:
        dev.close()
if __name__=='__main__':
    if len(sys.argv)!=2 or sys.argv[1] not in ('direct','ram'):raise SystemExit('Specify direct or ram')
    main(sys.argv[1])
