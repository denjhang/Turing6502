import wide
from wide import *
OUT=wide.OUT=ROOT.parent/'04-原始数据'
def pair(dev,rev):
    p=OUT/('pair-'+str(time.time_ns()))
    log=[]
    with capture(p.with_suffix('.wav')) as origin:
        time.sleep(.2)
        for k,(v,ref) in enumerate([(v,r) for v in ([8,4,2,1,0] if rev else [0,1,2,4,8]) for r in ([16,0] if rev else [0,16])]):
            a=bytes(128+round(v*math.sin(math.tau*261.63*i/8204)+ref*math.sin(math.tau*713*i/8204)) for i in range(4096))
            frames={i:frame(i)+bytes([143,13,0]) for i in set(a)}
            cmd=b''.join(frames[x] for x in a)
            t=time.perf_counter()
            r=send(dev,cmd,len(a)*2)
            log.append(dict(start=t-origin,end=time.perf_counter()-origin,v=v,ref=ref))
            p.with_suffix('.'+str(k)+'.bin').write_bytes(r)
            assert r[::2]==r[1::2]==a
        assert send(dev,frame(128),2)==bytes([128]*2)
        time.sleep(.25)
    p.with_suffix('.json').write_text(json.dumps(log))
    return readpair(p)
def readpair(p):
    log=json.loads(p.with_suffix('.json').read_text())
    with wav.open(str(p.with_suffix('.wav'))) as w:
        a=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    pk=abs(a).max()
    if len(a)/48000<log[-1]['end']:print('short');return None
    print('peak',pk)
    for b in log:
        print(b['v'],b['ref'],*[round(measure(a[:,0],b['start'],b['end'],h)[0],1) for h in [261.63,713]])
    return pk
if __name__=='__main__' and sys.argv[1:]==['--page03-26']:
    with board() as dev:
        setup(dev)
        for span in (16,24):
            for down in (False,True):
                r=take(dev,span,down)
                if r is None:r=take(dev,span,down)
                if r is None or r[0]>18000:raise SystemExit()
        for rev in (False,True):
            pk=pair(dev,rev)
            if pk is None:pk=pair(dev,rev)
            if pk is None or pk>22000:break
