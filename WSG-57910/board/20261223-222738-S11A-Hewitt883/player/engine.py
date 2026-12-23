"""Schedule S11A control changes and delays as one MPSSE stream. No PCM."""
import timed as t, host as h,ode,time,statistics
from itertools import groupby
# 3000 timer bytes measured 4784 frames at 42 us. GPIO command ~0.59 us.
unit=.200928/3000
def payload(s,muted=False):
    msg=bytearray(t.begin())
    for i,(k,step,packed,attack) in s.items():
        if attack:
            if muted:step=[1,4179,23050,25001][i]
            for d in range(5):
                msg+=t.put(i+4*d,(((step>>(4*d))&15)<<4) | (8 if d==4 and not muted else 0))
        msg+=t.put(i+20,packed&240 if muted else packed)
    msg+=t.finish()
    return bytes(msg)
def schedule(events,muted=False):
    # While running, only D0 toggles. At each update wait six clocks in
    # read mode before D7 releases the bus. Then update and resume.
    bundles=[]
    total=0
    prev=0
    for l,s in events:
        b=payload(s,muted)
        cost=.75*unit+(len(b)-2)/3*.59e-6
        n=round((l/60-total-cost)/unit)
        assert n>0 and l>prev
        msg=b"".join(t.wait(min(n-offset,65536)) for offset in range(0,n,65536))+b
        total+=n*unit+cost
        bundles.append((l,msg))
        prev=l
    return bundles
def blocks(seq):
    # Block boundaries always while running, less than ~1.2 s per write.
    b=bytearray()
    first=prev=0
    for tick,msg in seq:
        if tick-first>60 or len(b)+len(msg)>3900:
            if b:yield first,prev,bytes(b)
            first=prev
            b=bytearray()
        b+=msg
        prev=tick
    if b:yield first,prev,bytes(b)
def stream(tx,seq):
    log=[]
    chunks=list(blocks(seq))
    start=time.perf_counter()
    tx(t.setup+t.finish())
    for a,z,data in chunks:
        before=time.perf_counter()
        tx(data)
        log.append((a,z,len(data),before-start,time.perf_counter()-start))
    # Only after the final release: wait for all prior commands to drain.
    assert tx(b'\x81',1)==b'\x18'
    return time.perf_counter()-start,log
def dry(tx,*args):
    t.check_rom()
    t.reset(tx)
    try:
        # Dense four-part passage. Check every final register twice.
        clip=[(l-2892,s) for l,s in ode.events if 2892<l<=3252]
        seq=schedule(clip,True)
        print('test',len(clip),'groups',sum(len(b) for _,b in seq),'bytes',clip[-1][0]/60,'s')
        for rep in range(2):
            seed=h.encode([(1,0,0,0),(4179,0,0,0),(23050,0,0,0),(25001,0,0,0)])
            tx(b''.join(h.put(i,v) for i,v in enumerate(seed)))
            assert tx(t.snap,32)==seed
            duration,log=stream(tx,seq)
            tx(h.stop(True),1)
            got=tx(t.snap,32)
            again=tx(t.snap,32)
            print('duration',duration,'err ms',(duration-clip[-1][0]/60)*1000,'read',got.hex(),'same',got==again,flush=True)
            expect=list(h.decode(seed))
            for l,s in clip:
                for i,(_,_,packed,_) in s.items():expect[i]=(expect[i][0],0,packed>>4,0)
            assert again==got and got[20:]==h.encode(expect)[20:] and all(x[0]==y[0] for x,y in zip(h.decode(got),expect))
    finally:t.reset(tx)
if __name__=='__main__':
    h.bench=dry
    h.main()



