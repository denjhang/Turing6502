from paired import *
def bias(dev,rev):
    p=OUT/('bias-'+str(time.time_ns()))
    log=[]
    windows=[128,124,132,120,136,116,140,112,144,128]
    with capture(p.with_suffix('.wav')) as origin:
        time.sleep(.2)
        last=128
        for k,mid in enumerate(reversed(windows) if rev else windows):
            v=bytes([last+round((mid-last)*i/256) for i in range(256)])+bytes(mid+round(4*math.sin(math.tau*261.63*i/8204)) for i in range(3584))
            frames={i:frame(i)+bytes([143,13,0]) for i in set(v)}
            cmd=b''.join(frames[x] for x in v)
            t=time.perf_counter()
            r=send(dev,cmd,len(v)*2)
            log.append(dict(start=t-origin+256/8204,end=time.perf_counter()-origin,mid=mid))
            p.with_suffix('.'+str(k)+'.bin').write_bytes(r)
            assert r[::2]==r[1::2]==v
            last=mid
        assert send(dev,frame(128),2)==bytes([128]*2)
        time.sleep(.25)
    p.with_suffix('.json').write_text(json.dumps(log))
    with wav.open(str(p.with_suffix('.wav'))) as w:
        a=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    pk=abs(a).max()
    if len(a)/48000<log[-1]['end']:print('short');return None
    print('peak',pk)
    for b in log:
        print(b['mid'],*[round(measure(a[:,0],b['start'],b['end'],h)[0],1) for h in [261.63,523.26]])
    return pk
if __name__=='__main__' and sys.argv[1:]==['--page03-26']:
    with board() as dev:
        setup(dev)
        for rev in (False,True):
            pk=bias(dev,rev)
            if pk is None:pk=bias(dev,rev)
            if pk is None or pk>20000:break
