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

def vectors(k,test):
    if k=='freeze' and test!='center':raise ValueError('freeze requires center')
    fs=168000
    n=fs*2
    t=np.arange(n)/fs
    odd=np.arange(n)%2==1
    hz=np.where(odd,494,330)
    adr=64+np.floor(32*t*hz).astype(int)%32
    top=15 if k in weighted else 255
    low=4 if k in weighted else 63
    gain=np.where(odd,low,top)
    if test=='equal':gain.fill(top)
    if test=='solo':gain.fill(top);adr=64+np.floor(32*t*330).astype(int)%32
    if test=='center':adr.fill(80)
    if test.startswith('mini'):
        # Diagnostic only. Two adjacent U4 codes 7 and 8, no voice summation.
        if test=='miniSolo':hz=np.full(n,330)
        adr=np.where((t*hz)%1<0.5,78,80)
        if test!='miniPair':gain.fill(top)
    if test in ('softSolo','softEqual'):
        if test=='softSolo':adr=64+np.floor(32*t*330).astype(int)%32
        gain.fill(1)
    if test=='bit':
        adr.fill(80)
        gain=np.where(odd,7,8)
    if test=='fixed':
        adr.fill(80)
        gain.fill(top)
    if test.endswith('scale') and test!='scale':
        span=int(test[:-5])
        assert span in (1,3,7,15)
        adr=64+2*np.where((t*330)%1<0.5,(15-span)//2,(15+span)//2)
        gain=np.repeat(np.array([0,1,2,4,8,12,15,0]),n//8)
    if test=='probeMute':
        group=np.arange(n)*8//n
        hi=np.array([4,4,8,8,15,15,15,15])[group]
        adr=64+2*np.where((t*330)%1<0.5,0,hi)
        gain=np.array([0,3,0,3,0,3,15,0])[group]
    elif test=='probeAlias':
        # 0 vs 15 across saw, inverse saw, square, sine and triangle.
        # Each pair must repeat identically for a given code pair on 015D.
        group=np.arange(n)*8//n
        lo=np.array([64,126,144,24,32,64,78,64])[group]
        hi=np.array([94,96,128,8,48,72,80,94])[group]
        table=(root.parents[1]/'WSG-Phase-R2R-015D'/'ROM'/'U4_SST39SF040_015D_R2R_4bit.bin').read_bytes()
        assert [(table[i],table[j]) for i,j in zip(lo[::42000],hi[::42000])]==[(0,15)]*5+[(0,4),(7,8),(0,15)]
        adr=np.where((t*330)%1<0.5,lo,hi)
        gain.fill(3)
    elif test=='probeBits':
        group=np.arange(n)*8//n
        lo=np.array([0,0,0,0,8,8,8,8])[group]
        hi=lo^np.array([1,2,4,8]*2)[group]
        adr=64+2*np.where((t*330)%1<0.5,lo,hi)
        gain.fill(3)
    elif test in ('probeA','probeB','probeC','probeD'):
        group=np.arange(n)*8//n
        if test in ('probeA','probeB'):
            lo=78
            hi=64+2*(group+(8 if test=='probeB' else 0))
        elif test=='probeC':
            lo=np.array([72,72,72,72,64,64,78,78])[group]
            hi=np.array([72,73,74,75,65,66,79,76])[group]
        else:
            lo=np.array([0x48,0x48,0x48,0x48,0x40,0x40,0x50,0x4e])[group]
            hi=np.array([0x3c,0x13,0x76,0x1d,0x20,0x18,0x0,0x27])[group]
        adr=np.where((t*330)%1<0.5,lo,hi)
        gain.fill(2)
    elif test.startswith('probe'):
        group=np.arange(n)*8//n
        codes=[1,2,4,8,15,7,3,12]
        if test=='probeRev':codes=codes[::-1]
        adr=64+2*np.where((t*330)%1<0.5,0,np.array(codes)[group])
        gain.fill(1)
    if test=='scale':
        adr=64+np.floor(32*t*330).astype(int)%32
        gain=np.repeat(np.array([0,1,2,4,8,12,15,0])*(top//15),n//8)
    return adr.astype('u1'),gain.astype('u1')

def offline():
    for k in modes:
        for v in range(16 if k in weighted else 256):
            for x in range(256):audit(k,x,v,slot(k,x,v))
        for test in ('center','equal','pair','scale','fixed'):
            if k=='freeze' and test!='center':continue
            x,v=vectors(k,test)
            assert x.min()>=64 and x.max()<=95 and v.max()==(15 if k in weighted else 255)
        print(k,'command check OK')
    for k in modes:
        bad=slot(k,80,15)
        bad=bad.replace(D(232),D(236)) if k=='off' else bad.replace(D(236),D(232))
        try:audit(k,80,15,bad)
        except AssertionError:continue
        raise RuntimeError('missing D2 check')



def run(k,test):
    assert k in modes and __debug__
    import ftd2xx as ft
    addr,gain=vectors(k,test)
    lut=np.zeros((256,16,86),'u1')
    for v in np.unique(gain).tolist()+[0]:
        for x in range(256):
            lut[x,v]=np.frombuffer(audit(k,x,v,slot(k,x,v)),'u1')
    packets=[(p.tobytes(),lut[p,q].tobytes()+b'\x87') for p,q in zip(np.split(addr,2),np.split(gain,2))]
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
    cli=argparse.ArgumentParser()
    cli.add_argument('--wired-26',choices=modes)
    cli.add_argument('--test',choices=['probeMute','probeAlias','probeBits','probeA','probeB','probeC','probeD','probe','probeRev','1scale','3scale','7scale','15scale','softSolo','softEqual','miniSolo','miniEqual','miniPair','bit','solo','scale','center','pair','equal','fixed'])
    args=cli.parse_args()
    if bool(args.wired_26)!=bool(args.test):cli.error('provide both wiring and test')
    if args.wired_26:
        if not __debug__:raise RuntimeError('assertions required')
        run(args.wired_26,args.test)
    else:offline()

