"""015D3 BWV846. Fixed slot time, continuous outbound MPSSE. No audio device."""
import ctypes, gc, os, sys, time, threading
import numpy as np
from tx_loop import build, calibrate, root, FS, COUNT, pure, idle, clock, send, D,C,release,stop

def pack(song,tables,commands):
    # One gap distribution repeated for every complete frame. No moving pitch.
    n,r=divmod(commands-112,4)
    assert 0<=n<=4
    for a in song:
        frame=np.empty((len(a)//4,commands*3),'u1')
        start=0
        for lane in range(4):
            lut=tables[n+(lane<r)]
            end=start+lut.shape[1]
            frame[:,start:end]=lut[a[lane::4]]
            start=end
        assert start==frame.shape[1]
        yield frame.tobytes()

def main():
    folder=root/'计时优化'
    folder.mkdir(exist_ok=True)
    song,tables=build()
    if sys.argv[1:]!=['--wired-26']:
        for k in range(112,132):
            assert len(next(pack(song,tables,k)))==COUNT//4*k*3
        return
    import ftd2xx as ft
    target,=[t for t in (ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList()))
             if t['location']==26 and t['id']==0x04036014 and t['type']==8 and not t['flags']&1]
    if stop.exists():return
    trace=np.memmap(folder/f'live-{os.getpid()}.bin',mode='w+',dtype='int64',shape=(65537,4))
    trace.fill(0)
    quiet=pure(80,0)+idle*32
    quit_flag=threading.Event()
    def watcher():
        while not quit_flag.wait(.04):
            if stop.exists() or trace[0,0]:
                quit_flag.set()
    threading.Thread(target=watcher,daemon=True).start()
    dev=ft.open(target['index'])
    try:
        dev.setTimeouts(1000,2500)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        time.sleep(.05)
        dev.purge()
        send(dev,release+D(232)*8+b'\x8a\x97\x8d\x86\x1d\x00')
        try:
            send(dev,quiet)
            time.sleep(.25)
            base=calibrate(dev)
            k=max(112,min(131,round(112*8e6/base)))
            packets=list(pack(song,tables,k))
            print(os.getpid(),'QPC base ms',base/1e6,'commands/frame',k,'blocks',len(packets),flush=True)
            trace[0,2:]=[k,base]
            ctypes.windll.winmm.timeBeginPeriod(1)
            gc.disable()
            try:
                ctypes.windll.kernel32.SetThreadPriority(ctypes.windll.kernel32.GetCurrentThread(),2)
                i=pos=0
                end=clock()
                while not quit_flag.is_set():
                    data=packets[pos]
                    prev=end
                    t=clock()
                    send(dev,data)
                    end=clock()
                    trace[1+(i%65536)]=(i,t,end,t-prev)
                    i+=1
                    trace[0,1]=i
                    pos=(pos+1)%len(packets)
            finally:
                ctypes.windll.winmm.timeEndPeriod(1)
                gc.enable()
        finally:
            send(dev,quiet)
            time.sleep(.04)
    finally:
        quit_flag.set()
        dev.close()
        trace.flush()
    print('muted, closed',flush=True)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    main()
