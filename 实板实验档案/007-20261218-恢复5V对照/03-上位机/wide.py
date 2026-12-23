from gate import *
from relative import measure
def codes(span,v,n=2560):
    return bytes(128+round(span*v/15*math.sin(math.tau*261.63*i/8204)) for i in range(n))
def take(dev,span,down):
    p=OUT/('wide'+str(span)+'-'+str(time.time_ns()))
    log=[]
    with capture(p.with_suffix('.wav')) as origin:
        time.sleep(.2)
        for v in (range(15,-1,-1) if down else range(16)):
            a=codes(span,v)
            frames={i:frame(i)+bytes([143,13,0]) for i in set(a)}
            cmd=b''.join(frames[x] for x in a)
            t=time.perf_counter()
            r=send(dev,cmd,len(a)*2)
            log.append(dict(start=t-origin,end=time.perf_counter()-origin,v=v,span=span))
            p.with_suffix('.'+str(v)+'.bin').write_bytes(r)
            assert r[::2]==r[1::2]==a
        assert send(dev,frame(128),2)==bytes([128]*2)
        time.sleep(.25)
    p.with_suffix('.json').write_text(json.dumps(log))
    return review(p)
def review(p):
    log=json.loads(p.with_suffix('.json').read_text())
    with wav.open(str(p.with_suffix('.wav'))) as w:
        a=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    pk=abs(a).max()
    if len(a)/48000<log[-1]['end']:print('short');return None
    y=[]
    for b in sorted(log,key=lambda b:b['v']):
        r=p.with_suffix('.'+str(b['v'])+'.bin').read_bytes()
        assert r[::2]==r[1::2]==codes(b['span'],b['v'])
        y.append(measure(a[:,0],b['start'],b['end'],261.63)[0])
    y=np.array(y)
    rel=y/y[-1]
    print(p.stem,'down' if log[0]['v'] else 'up','peak',pk,'clipped',int((abs(a)>=32767).sum()),'amps',y.round(1).tolist(),'rel',(rel*100).round(1).tolist(),'err4',round(100*np.mean((rel[4:]-np.arange(4,16)/15)**2)**.5,2),flush=True)
    return pk,rel
if __name__=='__main__' and sys.argv[1:]==['--page03-26']:
    with board() as dev:
        setup(dev)
        for span in (16,24,32):
            for down in (False,True):
                r=take(dev,span,down)
                if r is None:r=take(dev,span,down)
                if r is None or r[0]>15000:raise SystemExit()
