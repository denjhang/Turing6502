from wide import *
from bulk import series
def levels(dev):
    seq=series('levels16')
    values=b''.join(s for name,s in seq)
    p=OUT/('levels16-'+str(time.time_ns()))
    frames={v:frame(v)+bytes([143,13,0]) for v in set(values)}
    cmd=b''.join(frames[v] for v in values)
    with capture(p.with_suffix('.wav')) as origin:
        time.sleep(.2)
        t=time.perf_counter()
        r=send(dev,cmd,len(values)*2)
        total=time.perf_counter()-t
        assert r[::2]==r[1::2]==values
        p.with_suffix('.input').write_bytes(values)
        p.with_suffix('.bin').write_bytes(r)
        p.with_suffix('.json').write_text(json.dumps(dict(start=t-origin,total=total)))
        assert send(dev,frame(128),2)==bytes([128]*2)
        time.sleep(.25)
    with wav.open(str(p.with_suffix('.wav'))) as w:
        a=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    print('peak',abs(a).max())
    if len(a)/48000 <t-origin+total:return None
    return abs(a).max()
if __name__=='__main__' and sys.argv[1:]==['--page03-26']:
    with board() as dev:
        setup(dev)
        dev.setTimeouts(8000,8000)
        for i in range(2):
            r=levels(dev)
            if r is None:r=levels(dev)
            if r is None or r>25000:raise SystemExit()
        for span in (2,4,8,16):
            result=run(dev,span)
            if result is None:result=run(dev,span)
            if result is None or result[0]>10000:break
