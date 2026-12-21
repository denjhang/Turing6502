"""014P. Compare wave banks with the exact same voice selection, then common envelope."""
import time_share as ts
import full as f
import sys
import numpy as np

def plan(key,start=91,seconds=4):
    ph,g=ts.schedule(start,seconds)
    bank={'S':0,'T':32,'R':64}[key[0]]
    ph=bank+((ph.astype(int)-64+(16 if bank==0 else 24 if bank==32 else 0))%32)
    mode=key[1]
    owner=np.empty(ph.shape[1],'u1')
    adr=ts.route(ph,g,1 if mode=='1' else 0,owner)
    idle=owner==255
    mid={0:[15,17], 32:[40,39],64:[80,76]}[bank]
    assert list(f.b.ROM[i] for i in mid)==[128,127]
    if bank!=64:adr[idle]=np.array(mid,'u1')[np.arange(idle.sum())%2]
    if mode=='1':
        gain=np.full(len(adr),255,'u1')
    elif mode=='2':
        gain=np.rint(255*np.minimum(1,g.sum(0))).astype('u1')
    assert gain.max()==255
    assert np.array_equal(adr[~idle],ph[owner[~idle],np.flatnonzero(~idle)])
    return adr,gain,owner

def run(keys,start=91,seconds=4):
    lut=np.empty((96,256,86),'u1')
    for x in range(96):
        for g in range(256):
            cmd=f.s.slot(x,g,'post')
            f.s.check(cmd,x,g)
            lut[x,g]=np.frombuffer(cmd,'u1')
    f.b.stream=f.s.stream
    for key in keys:
        assert key in ('T1','S1','R1','T2','S2','R2')
        adr,gain,owner=plan(key,start,seconds)
        for trial in range(2):
            p=f.b.play(key,(lut,list(zip(np.split(adr,seconds),np.split(gain,seconds)))))
            owner.tofile(p/'voice.bin')
            (p/'range.txt').write_text(f'{start} {seconds}')
            t,z=np.loadtxt(p/'capture.csv',delimiter=',').T
            print(key,p.name,round(float(max(t-z)),3),flush=True)
            if max(t-z)<.14 or seconds>6:break
if __name__=='__main__' and sys.argv[1:2]==['--dual-26']:
    run(sys.argv[2:])


