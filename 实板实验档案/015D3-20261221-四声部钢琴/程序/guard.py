"""Temporary scheduling guard for an identified Codex Git parent during live playback."""
import ctypes as c
import sys
from pathlib import Path
import numpy as np

root=Path(__file__).resolve().parents[1]
k=c.WinDLL('kernel32',use_last_error=True)
k.OpenProcess.restype=c.c_void_p

def target(pid,access,name):
    h=c.c_void_p(k.OpenProcess(access|0x1000,0,pid))
    path=c.create_unicode_buffer(1024)
    if not h.value or not k.QueryFullProcessImageNameW(h,0,path,c.byref(c.c_ulong(1024))) or Path(path.value).name.lower()!=name:
        raise RuntimeError('unexpected process')
    return h

def getmask(h):
    a,b=c.c_size_t(),c.c_size_t()
    if not k.GetProcessAffinityMask(h,c.byref(a),c.byref(b)):raise c.WinError(c.get_last_error())
    return a.value

def setmask(h,x):
    if not k.SetProcessAffinityMask(h,c.c_size_t(x)):raise c.WinError(c.get_last_error())

def guard(player,parent,dual=False):
    play=target(player,0x100000,'python.exe')
    if dual:
        proof=(root/'dual.out').read_text(encoding='utf8')
        if f'BWV846 015D stream {player} ' not in proof:raise RuntimeError('not the verified player')
        marker='dual-read'
    else:
        trace=np.memmap(root/'计时优化'/f'live-{player}.bin',mode='r',dtype='int64').reshape(-1,4)
        marker=int(trace[0,1])
    if not marker or k.WaitForSingleObject(play,0)!=258:raise RuntimeError('inactive player')
    h=target(parent,0x100600,'codex.exe')
    saved=getmask(h)
    new=saved&~1
    if not new or new==saved:raise RuntimeError('CPU0 already excluded or only processor')
    try:
        setmask(h,new)
        print('start',player,parent,hex(saved),hex(getmask(h)),marker,flush=True)
        while k.WaitForSingleObject(play,200)==258 and k.WaitForSingleObject(h,0)==258:
            if (root/'unguard.flag').exists():break
    finally:
        if k.WaitForSingleObject(h,0)==258 and getmask(h)==new:
            setmask(h,saved)
            print('restored',hex(getmask(h)),flush=True)
        k.CloseHandle(play)
        k.CloseHandle(h)

if __name__=='__main__':
    guard(int(sys.argv[1]),int(sys.argv[2]),sys.argv[3:]==['--dual'])
