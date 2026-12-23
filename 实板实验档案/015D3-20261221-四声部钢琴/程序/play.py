"""015D R2R. Sync plus D2 frozen control. Default offline. Each slot has one address, no PCM mix."""
from pathlib import Path
import sys, time, hashlib, argparse, json
import numpy as np

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root.parent/'014P-20261221-满档复音调度'/'程序'))
import step as bus
from capture import capture

modes=('sync','freeze')
weighted=('ladder','sync','freeze')
idle=232
def D(x):return bytes((128,x,255))
def C(x,mask=255):return bytes((130,x,mask))
release=C(0,0)

def slot(mode,x,v):
    # Active-low U6 CE remains high (D3), so D2 never enables U6.
    gate=4 if mode not in ('ladder','off') else 0
    early=4 if mode in ('track','sync','freeze') else 0
    def t(x):return D(x|gate)
    def h(x):return D(x|early)
    store=t(232)+C(x)+t(104)*2+t(72)*3+t(104)*2+t(232)*2
    read=release+t(104)+t(40)+h(40)+b'\x83'+h(56)+b'\x83'+h(120)+h(248)
    if mode in ('sync','freeze'):
        # D2 stays high through ROM address change. One low pulse only
        # after DQ is in volume mode, or none for the frozen control.
        low=D(232 if mode=='sync' else 236)
        end=D(236)+C(v,15)+D(236)+low+D(236)*3+release+D(236)*2
    elif mode=='brief':
        # With 014Q wiring U5 stays latched through CP and SRAM reads.
        # Lower D2 only after CS goes low, before the common WR pulse.
        read=release+t(104)+t(40)*2+b'\x83'+t(56)+b'\x83'+t(120)+t(248)
        end=C(v)+t(184)+h(184)+h(152)*2+h(184)+h(248)+release+D(232)+D(236)
    elif mode=='ladder':
        # D2 is CP, only one rising edge with /OE and /WE inactive.
        end=D(232)+C(v,15)+D(232)*2+D(236)*2+D(232)+release+D(232)*2
    else:
        # D2 controls the track switch. Delay relative to U7 WR# rising.
        delay={'track':0,'hold1':1,'hold2':2,'off':3}[mode]
        end=C(v)+h(184)+h(152)*2+h(184)+h(248)+release
        end+=D(232|early)*delay+D(236)*(3-delay)

    return store+read+end

def audit(k,x,v,cmd):
    assert len(cmd)==86
    d=idle|(0 if k in ('ladder','off') else 4)
    mask=0
    a=None
    events=[]
    i=0
    while i<len(cmd):
        op=cmd[i]
        if op==131:
            assert not mask and (d&248) in (40,56)
            events.append('read')
            i+=1
            continue
        _,q,m=cmd[i:i+3];i+=3
        if op==130:
            assert d&248 in (232,248) and m in (0,15,255)
            mask,a=m,q
            continue
        assert op==128 and m==255 and q&11==8 and (q^d).bit_count()<=1
        if not q&128:
            if not q&64:assert not mask and q&32
            if not q&32:assert mask==255 and q&64
        if d&248==72 and q&248==104:
            assert a==x and mask==255
            events.append('store')
        if not d&16 and q&16:
            assert q&248==56 and not mask
            events.append('cp')
        if k in weighted:
            if k=='freeze': assert q&4
            if k=='sync' and not q&4:
                assert d==236 and q==232 and mask==15 and a==v
            if not d&4 and q&4:
                assert d==232 and mask==15 and a==v
                events.append('gain')
        else:
            if k=='track':assert q&4
            if k=='off':assert not q&4
            if d&4 and not q&4:
                assert q==(184 if k=='brief' else 40)
                events.append('close')
            if d&248==152 and q&248==184:
                assert a==v and mask==255
                events.append('gain')
            if not d&4 and q&4:events.append('open')
        d=q
    expected=['store','read','cp','read','gain']
    if k=='freeze':expected=expected[:-1]
    if k.startswith('hold'):expected=['store','close',*expected[1:],'open']
    if k=='brief':expected=['store','read','cp','read','close','gain','open']
    assert events==expected and not mask and d==(232 if k in ('ladder','off') else 236)
    return cmd


FS=168000
start_at,duration=(93,3) if '--dense' in sys.argv else (91,6) if "--short" in sys.argv else (85,16)
def vectors(k,test):
    import time_share
    ph,env=time_share.schedule(start_at,duration)
    phase=np.empty(duration*FS,'u1')
    volume=np.empty_like(phase)
    for lane in range(4):
        phase[lane::4]=ph[lane,lane::4]
        volume[lane::4]=np.rint(15*env[lane,lane::4]).astype('u1')
    assert phase.min()>=64 and phase.max()<96
    assert all(volume[l::4].max()==15 for l in range(4))
    print('slots with 1-4 active voices:',np.bincount((volume.reshape(-1,4)>0).sum(axis=1)),flush=True)
    return phase,volume

def run(k,test):
    assert k in modes and __debug__
    import ftd2xx as ft
    addr,gain=vectors(k,test)
    lut=np.zeros((256,16,86),'u1')
    for v in np.unique(gain).tolist()+[0]:
        for x in range(256):
            lut[x,v]=np.frombuffer(audit(k,x,v,slot(k,x,v)),'u1')
    packets=[(p.tobytes(),lut[p,q].tobytes()+b'\x87') for p,q in zip(np.split(addr,duration),np.split(gain,duration))]
    target,=[t for t in (ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList()))
             if t['location']==26 and t['id']==0x04036014 and t['type']==8 and not t['flags']&1]
    p=root/'记录'/str(time.time_ns())
    p.mkdir(parents=True)
    print(p)
    (p/'mode.txt').write_text(k+'-'+test)
    addr.tofile(p/'phase.bin')
    gain.tofile(p/'gain.bin')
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
            with capture(p/'capture.wav') as start:
                time.sleep(.45)
                for j,(ph,cmd) in enumerate(packets):
                    t=time.perf_counter()-start
                    if dev.write(cmd)!=len(cmd):raise IOError('short write')
                    r=dev.read(2*len(ph))
                    u=time.perf_counter()-start
                    if r[::2]!=ph or r[1::2]!=ph:
                        (p/'failed.bin').write_bytes(r)
                        raise IOError('RAM mismatch')
                    log.append(dict(i=j,t=t,u=u,n=len(ph),sha=hashlib.sha256(r).hexdigest()))
                quiet()
                time.sleep(.45)
            (p/'log.json').write_text(json.dumps(log,indent=1))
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

if __name__=='__main__':
    if sys.argv[1:] in (['--wired-26'],['--wired-26','--short'],['--wired-26','--dense']):run('sync','bach'+str(start_at))
    else:vectors('sync','bach85')
