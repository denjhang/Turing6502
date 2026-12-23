from paired import *
from bulk import series
def offset(dev,mid,rev):
    seq=series('levels16')
    if rev:seq.reverse()
    a=bytes(v+mid-128 for tag,x in seq for v in x)
    p=OUT/('offset'+str(mid)+'-'+str(time.time_ns()))
    frames={i:frame(i)+bytes([143,13,0]) for i in set(a)}
    cmd=b''.join(frames[x] for x in a)
    def ramp(first,last):
        x=bytes(first+round((last-first)*i/512) for i in range(513))
        r=send(dev,b''.join(frame(i)+bytes([143,13,0]) for i in x),len(x)*2)
        assert r[::2]==r[1::2]==x
    ramp(128,mid)
    try:
        with capture(p.with_suffix('.wav')) as origin:
            time.sleep(.2)
            t=time.perf_counter()
            r=send(dev,cmd,len(a)*2)
            total=time.perf_counter()-t
            assert r[::2]==r[1::2]==a
            p.with_suffix('.input').write_bytes(a)
            p.with_suffix('.bin').write_bytes(r)
            p.with_suffix('.json').write_text(json.dumps(dict(start=t-origin,total=total,rev=rev,mid=mid)))
            time.sleep(.25)
    finally:ramp(mid,128)
    return report(p)
def report(p):
    m=json.loads(p.with_suffix('.json').read_text())
    seq=series('levels16')
    if m['rev']:seq.reverse()
    r=p.with_suffix('.bin').read_bytes()
    assert r[::2]==r[1::2]==bytes(v+m['mid']-128 for tag,x in seq for v in x)
    with wav.open(str(p.with_suffix('.wav'))) as w:
        a=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    pk=abs(a).max()
    t=m['start']
    if len(a)/48000<t+m['total'] or abs(m['total']-32768/8204)>.09:print('short or timing');return None
    y=np.array([measure(a[:,0],t+k*2048/8204+.073,t+(k+1)*2048/8204,261.63)[0] for k in range(16)])
    if m['rev']:y=y[::-1]
    rel=y/y[-1]
    print(p.stem,pk,'ratio',round(20*math.log10(y[-1]/np.median(y[:4])),2),'rel',(rel*100).round(1).tolist(),'err',round(100*np.mean((rel[4:]-np.arange(4,16)/15)**2)**.5,2),flush=True)
    return pk,rel
if __name__=='__main__' and sys.argv[1:]==['--page03-26']:
    with board() as dev:
        setup(dev)
        dev.setTimeouts(8000,8000)
        for mid in (144,152,160):
            for rev in (False,True):
                r=offset(dev,mid,rev)
                if r is None:r=offset(dev,mid,rev)
                if r is None or r[0]>12500:raise SystemExit()
