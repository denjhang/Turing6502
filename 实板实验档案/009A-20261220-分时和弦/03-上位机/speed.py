"""009A WSG Wave ROM 040. D7 is SRAM CE. No U6."""
from chord import F,RATE,OUT,quiet_points,patterns
from play import board,frame,capture,send,sys,json,time,wave,np,d
from audio import INPUT

def compact(v):
    # Same transitions as frame(), fewer repeated states. Release before read.
    return (d(240)*2+bytes([130,v,255])+d(112)*2+d(80)*3+d(112)*2+
            d(240)+INPUT+d(240)+d(112)+d(48)*3+b'\x83'+
            d(32)*2+d(48)*2+b'\x83'+d(112)+d(240))

def streaming(dev,group,rows):
    path=OUT/(group+'-'+str(time.time_ns()))
    path.mkdir()
    commands=[]
    for name,delay,a in rows:
        table={v:compact(v) if delay==-1 else frame(v)+(bytes([143,delay-1,0]) if delay else b'') for v in set(a)}
        commands.append(b''.join(table[v] for v in a))
    log=[]
    with capture(path/'capture.wav') as start:
        time.sleep(.25)
        for j,(name,delay,a) in enumerate(rows):
            if send(dev,frame(129),2)!=b'\x81\x81':raise IOError('center')
            time.sleep(.06)
            t=time.perf_counter()
            r=send(dev,commands[j],2*len(a))
            u=time.perf_counter()
            log.append(dict(name=name,delay=delay,t=t-start,u=u-start,n=len(a)))
            (path/'log.json').write_text(json.dumps(log,indent=2))
            (path/f'{j}.addr').write_bytes(a)
            (path/f'{j}.read').write_bytes(r)
            if r[::2]!=a or r[1::2]!=a:raise IOError('RAM mismatch')
        if send(dev,frame(129),2)!=b'\x81\x81':raise IOError('center')
        time.sleep(.3)
    return path

def spectrum(y):
    hz=np.fft.rfftfreq(131072,1/48000)
    z=abs(np.fft.rfft((y-y.mean())*np.hanning(len(y)),131072))*4/len(y)
    return hz,z

def analyse(p):
    with wave.open(str(p/'capture.wav')) as w:
        assert w.getparams()[:3]==(2,2,48000)
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    log=json.loads((p/'log.json').read_text())
    print(p.name,'clips',int((abs(x)>=32767).sum()),'duration',len(x)/48000,'end',round(log[-1]['u'],3))
    if len(x)/48000<log[-1]['u']:print('SHORT');return
    for j,l in enumerate(log):
        a=(p/f'{j}.addr').read_bytes()
        r=(p/f'{j}.read').read_bytes()
        assert r[::2]==r[1::2]==a and len(a)==l['n']
        y=x[round((l['t']+.07)*48000):round((l['u']-.05)*48000),0]
        hz,z=spectrum(y)
        peaks=np.where((z[1:-1]>z[:-2]) & (z[1:-1]>z[2:]) & (hz[1:-1]>100))[0]+1
        peaks=peaks[np.argsort(-z[peaks])]
        keep=[]
        for k in peaks:
            if all(abs(hz[k]-hz[h])>15 for h in keep):keep.append(k)
            if len(keep)==12:break
        print(l['name'],round(l['u']-l['t'],3),[(round(float(hz[k]),1),round(float(z[k]))) for k in keep])

if __name__=='__main__' and sys.argv[1:]==['--wave-26','pilot']:
    seq=[('test'+str(delay),delay,bytes(quiet_points())*240) for delay in [14,6,3,6,14]]
    with board() as dev:
        dev.setTimeouts(4000,4000)
        p=streaming(dev,'pilot',seq)
    analyse(p)

def short_runs():
    for tag,tests in [('pair',[(14,'222'),(-1,'222')]),('fast',[(-1,'222'),(-1,'321')]),('other',[(-1,'132'),(-1,'213')])]:
        seq=[(mode,delay,voices(delay,mode,.50)) for delay,mode in tests]
        with board() as dev:
            dev.setTimeouts(4000,4000)
            p=streaming(dev,tag,seq)
        analyse(p)

if __name__=='__main__' and sys.argv[1:]==['--wave-26','fastpilot']:
    seq=[('x'+str(delay),delay,bytes(quiet_points())*count) for delay,count in [(3,500),(1,960),(0,1600),(1,960)]]
    with board() as dev:
        dev.setTimeouts(4000,4000)
        p=streaming(dev,'fastpilot',seq)
    analyse(p)

if __name__=='__main__' and sys.argv[1:]==['--wave-26','compact']:
    seq=[('x'+str(delay),delay,bytes(quiet_points())*count) for delay,count in [(-1,2800),(-1,3300)]]
    with board() as dev:
        dev.setTimeouts(4000,4000)
        p=streaming(dev,'compact',seq)
    analyse(p)

rates={14:8205,6:17402,3:30012,1:58060,0:110820,-1:208140}
def voices(delay,mode,seconds=.74):
    rate=rates[delay]
    n=6*round(seconds*rate/6)
    slots=np.array(['CEG-'.index(v) for v in patterns[mode]])
    steps=np.rint(np.append(F,0)*(1<<20)/rate).astype(np.int64)
    i=np.arange(n,dtype=np.int64)
    phase=i*steps[slots[i%6]]
    return np.array(quiet_points(),dtype=np.uint8)[(phase&0xfffff)>>15].tobytes()

if __name__=='__main__' and len(sys.argv)==3 and sys.argv[1]=='--wave-26' and sys.argv[2] in ('sweep','loud','levels'):
    tag=sys.argv[2]
    modes={'sweep':[(k,'222') for k in (14,6,3,1,0,-1,14)],
           'loud':[(-1,m) for m in ('222','321','132','213','222')],
           'levels':[(-1,m) for m in ('222','122','212','221','222')]}
    seq=[(name,delay,voices(delay,name)) for delay,name in modes[tag]]
    with board() as dev:
        dev.setTimeouts(4000,4000)
        p=streaming(dev,tag,seq)
    analyse(p)
if __name__=='__main__' and sys.argv[1:]==['--wave-26','pairs']:
    short_runs()

def continuous():
    rate=rates[-1]
    m=round(.28*rate/6)
    rng=np.random.default_rng(902)
    seq=[]
    for k,mode in enumerate(('222','321','132','213','222')):
        s=np.tile(['CEG-'.index(v) for v in patterns[mode]],(m,1))
        if k:
            width=round(.018*rate/6)
            prev=seq[-1][-1]
            # Move from the old schedule to the new one over 18 ms.
            change=rng.random(width)<np.linspace(1,0,width)
            s[:width][change]=prev
        seq.append(s)
    ids=np.concatenate(seq).ravel()
    steps=np.rint(F*(1<<20)/rate).astype(np.int64)
    phase=np.arange(len(ids),dtype=np.int64)*steps[ids]
    return np.array(quiet_points(),dtype=np.uint8)[(phase&0xfffff)>>15].tobytes()

if __name__=='__main__' and sys.argv[1:]==['--wave-26','continuous']:
    with board() as dev:
        dev.setTimeouts(4000,4000)
        p=streaming(dev,'continuous',[('crossfade',-1,continuous())])
    analyse(p)
