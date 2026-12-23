"""USB PnP only."""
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
    chunks=200
    size=len(raw)//chunks
    headers=[Header(c.addressof(raw)+i*size,size) for i in range(chunks)]
    prepared=[]
    ok(mm.waveInOpen(c.byref(h),i,c.byref(fmt),0,0,0))
    try:
        try:
            for hdr in headers:
                args=(h,c.byref(hdr),c.sizeof(hdr))
                ok(mm.waveInPrepareHeader(*args))
                prepared.append(args)
                ok(mm.waveInAddBuffer(*args))
            ok(mm.waveInStart(h))
            yield time.perf_counter()
        finally:
            mm.waveInStop(h)
            mm.waveInReset(h)
            for args in prepared:
                mm.waveInUnprepareHeader(*args)
    finally:
        mm.waveInClose(h)
        with wave.open(str(path),'wb') as wav:
            wav.setparams((2,2,48000,0,'NONE','not compressed'))
            pcm=b''.join(c.string_at(hdr.data,hdr.used) for hdr in headers if hdr.used)
            wav.writeframes(pcm)
        print('captured',len(pcm)/192000,'s',path)
