"""014F. U7-2 buffered midpoint. Legacy 014D tables for comparison only. Triple time-division, no software mixing."""
import argparse,time,json
import numpy as np
import bench
from bench import b,w,runner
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
def plan(mode):
    if mode=='postnull':
        return [('post-'+name,ns,g,n,hz) for name,ns,g,n,hz in plan('nulls')]
    if mode in ('song','even'):
        chords=[('C',[60,64,67]),('Am',[57,60,64]),('F',[53,57,60]),('G',[55,59,62]),('C',[60,64,67])]
        return [('post-'+mode+'-'+name,[440*2**((k-69)/12) for k in mid],
            [201,201,201] if mode=='even' else [201,192,211],48500,57300) for name,mid in chords]
    if mode in ('post','tight'):
        return [(mode+'-'+name,ns,g,n,hz) for name,ns,g,n,hz in plan('levels')]
    eq=[201]*3
    if mode=='tune':
        return [('cal',[48000/192,48000/152,48000/128],eq,24000,48000)]
    if mode=='levels':
        return [(label,C4,g,35520,57300) for label,g in [
          ('equal',eq),('softE',[201,182,201]),('softG',[201,201,182]),
          ('softC',[182,201,201]),('restore',eq)]]
    if mode=='nulls':
        return [(label,ns,[201,182,201],35520,57300) for label,ns in [
          ('dc',[0,0,0]),('noE',[C4[0],0,C4[2]]),('Eonly',[0,C4[1],0]),
          ('softE',C4),('dc2',[0,0,0])]]
    raise ValueError(mode)
def make(row):
    name,notes,g,n,hz=row
    phase=np.rint(np.arange(n)[:,None]*np.array(notes)*32/hz).astype(int)%32
    phase=np.where(np.array(notes)>0,phase,0)
    phase[-1]=0
    lev=np.broadcast_to(g,(n,3))
    if name.startswith(('post-song-','post-even-')):
        # Each of three voices uses original U4 sine (codes 124 through 131). Only U7 gets the envelope.
        codes=[174,176,178,180,182,184,186,188,191,194,197,201,211]
        db=[-41.86,-38.54,-35.405,-31.48,-30.2,-27.165,-25.155,-23.015,-20.585,-19.225,-18.28,-16.26,-14.165]
        peaks=np.interp(g,codes,db)
        t=np.arange(n)/(n-1)
        env=np.interp(t,[0,.026,.09,.95,1],[0,1,1,0,0])
        lev=np.rint(np.interp(db[0]+env[:,None]*(peaks-db[0]),db,codes))
    if name.startswith(('post-curved-','post-shared-')):
        t=np.arange(n)/(n-1)
        env=np.interp(t,[0,.026,.09,.95,1],[0,1,1,0,0])
        lev=np.rint(np.power(10.,(env[:,None]-1)*26/20)*np.asarray(g))
        lev[:3]=lev[-3:]=0
    return phase.astype(np.uint8).ravel(),lev.astype(np.uint8).ravel()
def build(row):
    a,v=make(row)
    assert v.min()>=0 and v.max()<=232
    codes,idx=np.unique(v,return_inverse=True)
    table=[]
    for g in codes:
        for x in range(32):
            kind=row[0].partition('-')[0]
            cmd=slot(x,int(g),kind if kind in ('post','tight') else 'pre')
            check(cmd,x,g);table.append(cmd)
    m=np.frombuffer(b''.join(table),np.uint8).reshape(len(table),-1)
    return m[idx.ravel()*32+a].tobytes(),a,v
def stream(dev,p,items):
    packets=[build(row) for row in items]
    log=[]
    with b.capture(p/'capture.wav') as start:
        now=lambda:time.perf_counter()-start
        def move(a,v):
            t=now(); values=bench.ramp(a,v,2.5); raw=bytearray()
            for i,g in enumerate(values):
                wait=t+.0025*i-now()
                if wait>0:time.sleep(wait)
                q=w.send(dev,runner.volume(g)+w.state(w.READ,0)+b'\x83'+w.state(w.IDLE,0),1)
                raw+=q
                if q!=bytes(1):raise IOError('RAM changed')
            log.append(dict(t=t,u=now(),kind='move',initial=a,v=v))
            (p/f'{len(log)-1}.read').write_bytes(raw)
        time.sleep(.28)
        move(0,int(packets[0][2][0]))
        time.sleep(.55)
        for i,((cmd,a,v),row) in enumerate(zip(packets,items),start=1):
            t=now()
            raw=w.send(dev,cmd,2*len(a))
            u=now()
            (p/f'{i}.read').write_bytes(raw)
            (p/f'{i}.addr').write_bytes(a.tobytes())
            (p/f'{i}.gain').write_bytes(v.tobytes())
            errors=int((np.frombuffer(raw,np.uint8).reshape(-1,2)!=a[:,None]).sum())
            log.append(dict(t=t,u=u,kind='chord',row=row,errors=errors))
            print(row[0],errors,round(len(a)/(u-t)),flush=True)
            (p/'log.json').write_text(json.dumps(log,indent=1))
            if errors:raise IOError('phase mismatch')
            time.sleep(.112)
        move(int(v[-1]),0)
        time.sleep(.76)
        (p/'log.json').write_text(json.dumps(log,indent=1))
def spectrum(y):
    n=len(y);h=np.hanning(n)
    f=np.fft.rfftfreq(n,1/48000)
    power=2*abs(np.fft.rfft((y-y.mean())*h))**2/(n*(h@h)*32768**2)
    return f,power
def review(p):
    x,log=b.audio(p)
    if len(x)/48000-log[-1]['u']<.5:raise IOError('short WAV')
    for j,r in enumerate(log[1:-1],1):
        y=x[round((r['t']+.055)*48000):round((r['u']-.045)*48000),0]
        f,z=spectrum(y)
        candidates=np.flatnonzero((f>=120)&(f<1200))
        peaks=[]
        for k in candidates[np.argsort(z[candidates])[::-1]]:
            if all(abs(f[k]-hz)>18 for hz,lvl in peaks):
                peaks.append((round(float(f[k]),2),round(float(10*np.log10(z[abs(f-f[k])<12].sum()+1e-20)),1)))
                if len(peaks)>=6:break
        print(j,r['row'][0],peaks,flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['tune','levels','nulls','post','tight','postnull','song','even'])
    ap.add_argument('--dual-26',action='store_true',required=True)
    m=ap.parse_args().mode
    b.stream=stream
    review(b.play(m,plan(m)))
