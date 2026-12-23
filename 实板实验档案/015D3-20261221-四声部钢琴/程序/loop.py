from play import D,C,release,idle,slot,audit,root,bus,FS
from concurrent.futures import ThreadPoolExecutor
import sys,time,os
import numpy as np
import time_share
stop=root/'stop.flag'
duration=118
def prepare(j,lut):
    ph,env=time_share.schedule(j,1)
    a=np.empty(FS,'u1')
    v=np.empty_like(a)
    for l in range(4):
        a[l::4]=ph[l,l::4]
        v[l::4]=np.rint(15*env[l,l::4]).astype('u1')
    assert 64<=a.min() and a.max()<96 and v.max()<=15
    return a.tobytes(),lut[a,v].tobytes()+b'\x87'

def run():
    if not __debug__ or stop.exists():raise RuntimeError('disabled')
    import ftd2xx as ft
    lut=np.zeros((96,16,86),'u1')
    for x in range(64,96):
        for v in range(16):
            lut[x,v]=np.frombuffer(audit('sync',x,v,slot('sync',x,v)),'u1')
    k='sync'
    test='loop'
    target,=[t for t in (ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList()))
             if t['location']==26 and t['id']==0x04036014 and t['type']==8 and not t['flags']&1]
    p=root/'循环'/str(time.time_ns())
    p.mkdir(parents=True)
    print('BWV846 015D hardware loop',os.getpid(),p,flush=True)
    rest=232 if k=='ladder' else 236
    settle=D(rest)*8
    mute=lut[80,0].tobytes()
    if k=='freeze':mute=audit('sync',80,0,slot('sync',80,0))
    if k=='off':
        # Keep the gate open for the muted midpoint before/after the control.
        mute=audit('track',80,0,slot('track',80,0))
    def quiet():
        if bus.send(dev,mute+settle+b'\x81',3)!=bytes([80,80,rest]):
            raise IOError('midpoint / idle check')
    log=[]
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
        (p/'initial.bin').write_bytes(old[:1])
        try:
            quiet()
            if k=='freeze':
                init=audit('sync',80,15,slot('sync',80,15))
                if bus.send(dev,init+settle+b'\x81',3)!=bytes([80,80,rest]):
                    raise IOError('preload')
            time.sleep(.65)
            with ThreadPoolExecutor(max_workers=1) as pool:
                pending=pool.submit(prepare,0,lut)
                i=0
                while not stop.exists():
                    ph,cmd=pending.result()
                    pending=pool.submit(prepare,(i+1)%duration,lut)
                    if dev.write(cmd)!=len(cmd):raise IOError('short write')
                    data=dev.read(len(ph)*2)
                    if data[::2]!=ph or data[1::2]!=ph:raise IOError('SRAM mismatch')
                    if i%10==0 or i%duration in (0,117):
                        print(time.strftime('%H:%M:%S'), 'cycle',1+i//duration,'second',1+i%duration,'SRAM OK',flush=True)
                    i+=1
        finally:
            quiet()
            t=lambda d:D(d|(rest&4))*8
            restore=t(232)+C(old[0])+t(104)+t(72)+t(104)+t(232)+release+t(104)+t(40)+b'\x83'+t(104)+settle
            check=bus.send(dev,restore,1)
            (p/'restore.txt').write_text(f'{old[0]:02X} -> {check.hex()}')
            if check!=old[:1]:raise IOError('RAM restore')
    finally:
        try:dev.write(release+settle+b'\x87')
        finally:dev.close()


    print('Muted, RAM restored, device closed',flush=True)
if __name__=='__main__' and sys.argv[1:]==['--wired-26','--loop']:run()
