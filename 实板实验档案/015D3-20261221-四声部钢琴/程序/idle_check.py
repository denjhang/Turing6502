import sys, time, threading,ctypes, numpy as np
from play import D,release,root,bus
from tx_loop import pure,send
import ftd2xx as ft
def check():
    out=root/'计时优化'
    out.mkdir(exist_ok=True)
    target,=[t for t in (ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList()))
             if t['location']==26 and t['id']==0x04036014 and t['type']==8 and not t['flags']&1]
    dev=ft.open(target['index'])
    flag=threading.Event()
    ticks=[]
    def heartbeat():
        while not flag.is_set():
            ticks.append(time.perf_counter_ns())
            time.sleep(.002)
    t=threading.Thread(target=heartbeat)
    t.start()
    try:
        dev.setTimeouts(1000,2500)
        dev.setBitMode(0,0);dev.setBitMode(0,2)
        time.sleep(.05);dev.purge()
        send(dev,release+D(232)*8+b'\x8a\x97\x8d\x86\x1d\x00')
        send(dev,pure(80,0)+D(236)*32)
        for mode,count in [('baseline',37632),('usb64',37632),('noIn',37632),('32k',10752)]:
            if mode=='usb64':dev.setUSBParameters(65536,65536)
            if mode=='noIn':dev.stopInTask()
            packet=D(236)*count
            ts=[]
            until=time.perf_counter_ns()+7_000_000_000
            while time.perf_counter_ns()<until:
                a=time.perf_counter_ns()
                send(dev,packet)
                ts.append((a,time.perf_counter_ns()))
            x=np.array(ts)
            w=(x[:,1]-x[:,0])*1e-6
            print(mode,len(w),np.percentile(w,[50,95,99,100]),'long',sum(w>16), 'heartbeat max',np.diff(ticks).max()/1e6,flush=True)
            np.savetxt(out/(mode+'.csv'),x,fmt='%d',delimiter=',')
    finally:
        flag.set();t.join()
        try:dev.restartInTask()
        finally:dev.close()
        np.savetxt(out/'heart.csv',ticks,fmt='%d')
if __name__=='__main__' and sys.argv[1:]==['--idle-26']:check()
