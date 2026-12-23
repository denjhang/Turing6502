"""USB PnP only."""
import ctypes as c
from contextlib import contextmanager
from datetime import datetime
import time, csv, sys, wave
from pathlib import Path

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
    raw=c.create_string_buffer(fmt.avg*480)
    hdr=Header(c.addressof(raw),len(raw))
    args=(h,c.byref(hdr),c.sizeof(hdr))
    ok(mm.waveInOpen(c.byref(h),i,c.byref(fmt),0,0,0))
    try:
        ok(mm.waveInPrepareHeader(*args))
        try:
            ok(mm.waveInAddBuffer(*args))
            try:
                ok(mm.waveInStart(h))
                started=time.perf_counter()
                while True:
                    pos=(c.c_uint*3)(4,0,0)  # TIME_BYTES
                    ok(mm.waveInGetPosition(h,c.byref(pos),c.sizeof(pos)))
                    if pos[0] not in (1,2,4): raise RuntimeError('unsupported capture clock')
                    elapsed=pos[1]/{1:1000,2:fmt.rate,4:fmt.avg}[pos[0]]
                    now=time.perf_counter()
                    if elapsed>=.15:break
                    if now-started>4:raise RuntimeError('capture not ready')
                    time.sleep(.01)
                print('capture warmup',round(now-started,3),'recorded',elapsed,flush=True)
                import threading
                events=[]
                done=threading.Event()
                def check():
                    while not done.wait(.1):
                        pos=(c.c_uint*3)(4,0,0)
                        if mm.waveInGetPosition(h,c.byref(pos),c.sizeof(pos))==0 and pos[0]==4:
                            events.append([round(time.perf_counter()-now+elapsed,4),pos[1]/fmt.avg])
                worker=threading.Thread(target=check)
                worker.start()
                def position():
                    v=(c.c_uint*3)(4,0,0)
                    ok(mm.waveInGetPosition(h,c.byref(v),c.sizeof(v)))
                    assert v[0]==4
                    return v[1]/fmt.avg
                try:yield position
                finally:
                    done.set()
                    worker.join()
                    with path.with_suffix('.csv').open('w',newline='') as f:csv.writer(f).writerows(events)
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


