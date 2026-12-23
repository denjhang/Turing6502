import argparse,csv,time,json,hashlib
import numpy as np
import score,dual as b
from pathlib import Path
root=score.root
def assign():
    lanes=[[] for _ in range(4)]
    # Spread the single five-note attack: anticipate lower G by 52 ms.
    score4=sorted((t-40/768 if key==55 and round(t*768)==72556 else t,end,key,v)
                  for t,end,key,v in score.read())
    for t,end,key,v in score4:
        def cost(q):
            if not q:return -1
            a,e,k,_,stop=q[-1]
            return (max(0,e-t)*2+max(0,.088-(t-a))*100+
                    abs(key-k)*.003+min(.13,max(0,stop-t)))
        lane=min(lanes,key=cost)
        if lane:lane[-1][4]=min(t,lane[-1][4])
        lane.append([t,end,key,v,end+.14])
    return lanes
w=b.w
D=lambda d:bytes([128,d,255])
C=lambda v:bytes([130,v,255])
C4=[261.625565,329.627557,391.995436]
def slot(x,g,variant='pre'):
    # CP low. Write phase with RAM enabled, DAC deselected. Then close RAM.
    store=D(232)+C(x)+D(104)*2+D(72)*3+D(104)*2+D(232)*2
    # Change DQ while both chips are disabled. Explicit CS and WR ordering.
    level=C(g)+D(232)+D(168)+D(136)*2+D(168)+D(232)+w.C_INPUT+D(232)
    # Enable RAM, read around CP rise, release before driving C again.
    play=D(104)+D(40)*2+b'\x83'+D(56)*2+b'\x83'+D(40)+D(104)+D(232)
    if variant=='post':
        read=w.C_INPUT+D(104)+D(40)*2+b'\x83'+D(56)+b'\x83'+D(120)+D(248)
        update=C(g)+D(184)+D(152)*2+D(184)+D(248)+w.C_INPUT+D(232)*3
        assert len(read+update)==len(level+play)
        return store+read+update
    if variant=='tight':
        # Keep CS low after WR rises, release DQ before enabling SRAM.
        update=C(g)+D(168)+D(136)*2+D(168)+w.C_INPUT+D(168)
        read=D(40)+b'\x83'+D(56)*2+b'\x83'+D(40)+D(104)+D(232)*5
        assert len(read+update)==len(level+play)
        return store+update+read
    assert variant=='pre'
    return store+level+play
def check(cmd,x,g):
    d=232; output=False; writes=[]; latches=[]; clocks=[]; reads=0
    i=0
    while i<len(cmd):
        if cmd[i]==131:
            assert not output and d in (40,56)
            reads+=1;i+=1; continue
        op,a,m=cmd[i:i+3];i+=3
        if op==130:
            assert d in (232,248) or (d==168 and m==0)
            output=bool(m);data=a
        else:
            assert op==128 and m==255 and (a&15)==8
            assert bin(d^a).count('1')<=1
            if a in (72,136,152):assert output
            if a in (40,56):assert not output
            if d==72 and a==104:writes.append(data)
            if (d,a) in [(136,168),(152,184)]:latches.append(data)
            if d==40 and a==56:clocks.append(reads)
            d=a
    assert writes==[x] and latches==[g] and clocks==[1] and reads==2 and d==232 and not output

def prepare(fs):
    # Send an address and gain only. Never generate PCM or access a sound output.
    table=np.empty((32,256,86),np.uint8)
    for x in range(32):
        for g in range(256):
            cmd=slot(x,g,'post')
            check(cmd,x,g)
            table[x,g]=np.frombuffer(cmd,np.uint8)
    lanes=assign()
    notes=sorted((a,k,i,e,v,z) for i,lane in enumerate(lanes) for a,e,k,v,z in lane)
    schedule=[]
    peaks=[]
    for j in range(118):
        ph=np.zeros(fs,np.uint8)
        gain=np.zeros(fs,np.uint8)
        times=sorted({j,j+1}|{u for a,k,i,e,v,z in notes for u in (a,z) if j<u<j+1})
        for lo,hi in zip(times,times[1:]):
            active=sorted((i,a,k,e,v,z) for a,k,i,e,v,z in notes if a<=lo<z)
            for n,(i,a,key,e,vel,z) in enumerate(active):
                pos=np.arange(round((lo-j)*fs)+n,round((hi-j)*fs),len(active))
                t=pos/fs+j-a
                freq=440*2**((key-69)/12)
                ph[pos]=np.rint(t*freq*32).astype(int)%32
                # Peak 255 for every key. Velocity controls decay, never attack height.
                attack=np.clip(t/.004,0,1)
                u=np.maximum(0,t-.014)
                tau=1.95*(261.63/freq)**.20*(vel/65)**.28
                env=attack*(.25*np.exp(-u/.17)+.75*np.exp(-u/tau))
                env*=np.exp(-np.maximum(0,t+a-e)/.046)*np.clip((z-a-t)/.015,0,1)
                gain[pos]=np.rint(255*env).clip(0,255).astype(np.uint8)
                if j<=a+.008<j+1:peaks.append([key,a,int(gain[pos].max())])
        schedule.append((ph,gain))
    print('attacks',len(peaks),'full',sum(v==255 for k,t,v in peaks),flush=True)
    (root/'attacks.json').write_text(json.dumps(peaks))
    return table,schedule
def stream(dev,p,items):
    table,schedule=items
    info=[]
    # Prebuild the exact bus transactions before opening capture.
    packets=[(ph.tobytes(),table[ph,v].tobytes()+b'\x87') for ph,v in schedule]
    (p/'gain.bin').write_bytes(b''.join(v.tobytes() for ph,v in schedule))
    (p/'phase.bin').write_bytes(b''.join(ph for ph,cmd in packets))
    with b.capture(p/'capture.wav') as start:
        time.sleep(.45)
        for j,(ph,cmd) in enumerate(packets):
            t=time.perf_counter()-start
            if dev.write(cmd)!=len(cmd):raise IOError('short write')
            r=dev.read(len(ph)*2)
            u=time.perf_counter()-start
            if r[::2]!=ph or r[1::2]!=ph:
                (p/'failed.bin').write_bytes(r);raise IOError('RAM mismatch')
            info.append(dict(i=j,t=t,u=u,n=len(ph),sha=hashlib.sha256(r).hexdigest()))
            if j%10==0:print(j,round(u-t,3),flush=True)
        b.gain(dev,0)
        time.sleep(.45)
    (p/'log.json').write_text(json.dumps(info,indent=1))
if __name__=='__main__':
    import sys
    if sys.argv[1:]==['--dual-26']:
        b.stream=stream
        print(b.play('U4-sine-U7-255',prepare(168000)))

