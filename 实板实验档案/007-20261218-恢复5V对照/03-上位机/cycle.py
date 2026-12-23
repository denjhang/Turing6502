from offset import *
def cycle(dev,mid):
    seq=series('levels16')
    q=OUT/('cycle'+str(mid)+'-'+str(time.time_ns()))
    def ramp(first,last):
        x=bytes(first+round((last-first)*i/512) for i in range(513))
        r=send(dev,b''.join(frame(i)+bytes([143,13,0]) for i in x),len(x)*2)
        assert r[::2]==r[1::2]==x
    ramp(128,mid)
    log=[]
    try:
        with capture(q.with_suffix('.wav')) as origin:
            time.sleep(.2)
            for i,(tag,x) in enumerate(seq+seq[::-1]):
                a=bytes(v+mid-128 for v in x)
                frames={j:frame(j)+bytes([143,13,0]) for j in set(a)}
                cmd=b''.join(frames[j] for j in a)
                t=time.perf_counter()
                r=send(dev,cmd,len(a)*2)
                log.append(dict(start=t-origin,end=time.perf_counter()-origin,v=int(tag[3:]),mid=mid))
                q.with_suffix('.'+str(i)+'.bin').write_bytes(r)
                assert r[::2]==r[1::2]==a
            q.with_suffix('.json').write_text(json.dumps(log))
            time.sleep(.25)
    finally:ramp(mid,128)
    return analyze(q)
def analyze(q):
    log=json.loads(q.with_suffix('.json').read_text())
    with wav.open(str(q.with_suffix('.wav'))) as w:
        a=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    pk=abs(a).max()
    if len(a)/48000<log[-1]['end']:print('short');return None
    result=[]
    for d in (log[:16],log[16:][::-1]):
        y=np.array([measure(a[:,0],b['start']+.025,b['end'],261.63)[0] for b in d])
        rel=y/y[-1]
        print(q.stem,pk,'ratio',round(20*math.log10(y[-1]/np.median(y[:4])),2),'rel',(rel*100).round(1).tolist(),'err',round(100*np.mean((rel[4:]-np.arange(4,16)/15)**2)**.5,2),flush=True)
        result.append(rel)
    return pk,result
if __name__=='__main__' and sys.argv[1:]==['--page03-26']:
    with board() as dev:
        setup(dev)
        for mid in (128,144,152,160):
            r=cycle(dev,mid)
            if r is None:r=cycle(dev,mid)
            if r is None or r[0]>29000:break
