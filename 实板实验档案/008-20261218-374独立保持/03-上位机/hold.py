from bridge import *
import numpy as np, wave, json
def stim(n,span,ka,kb):
    return bytes((span[1] if i%k<k//2 else span[0]) if isinstance(span,(tuple,list)) else 128+(span if i%k<k//2 else -span) for i in range(n) for k in (ka,kb))
def take(dev,span,ka,kb,order):
    a=stim(3200,span,ka,kb)
    p=OUT/('hold-'+str(time.time_ns()))
    log=[]
    cmd={}
    for mode in set(order):
        def part(j,v):
            raw=frame(v)
            if mode!='AB'[j%2]:raw=raw.replace(d(32),d(48))
            return raw+bytes([143,13,0])
        cmd[mode]=b''.join(part(j,v) for j,v in enumerate(a))
    with capture(p.with_suffix('.wav')) as start:
        time.sleep(.24)
        for i,m in enumerate(order):
            assert send(dev,frame(128),2)==bytes([128,128])
            time.sleep(.075)
            t=time.perf_counter()
            r=send(dev,cmd[m],len(a)*2)
            u=time.perf_counter()
            log.append(dict(mode=m,t=t-start,u=u-start))
            p.with_suffix('.'+str(i)+'.bin').write_bytes(r)
            if r[::2]!=a or r[1::2]!=a:raise IOError('SRAM mismatch')
        assert send(dev,frame(128),2)==bytes([128,128])
        time.sleep(.2)
    p.with_suffix('.json').write_text(json.dumps(dict(span=span,ka=ka,kb=kb,log=log)))
    return analyze(p)
def analyze(p):
    data=json.loads(p.with_suffix('.json').read_text())
    log=data['log']
    with wave.open(str(p.with_suffix('.wav'))) as w:
        assert w.getparams()[:3]==(2,2,48000)
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    a=stim(3200,data['span'],data['ka'],data['kb'])
    for i in range(len(log)):
        r=p.with_suffix('.'+str(i)+'.bin').read_bytes()
        assert r[::2]==r[1::2]==a
    print(p.stem,'span',data['span'],'peak',abs(x).max(),'clipped',int((abs(x)>=32767).sum()))
    if len(x)/48000<log[-1]['u']:print('short');return 'short'
    amps=[]
    for row in log:
        y=x[round((row['t']+.11)*48000):round((row['u']-.09)*48000),0]
        z=abs(np.fft.rfft((y-y.mean())*np.hanning(len(y)),131072))*4/len(y)
        hz=np.fft.rfftfreq(131072,1/48000)
        peaks=[np.argmax(z*(abs(hz-4102/k)<6)) for k in (data['ka'],data['kb'])]
        amps.append(z[peaks])
        print(row['mode'],round(row['u']-row['t'],3),hz[peaks].round(2).tolist(),z[peaks].round(1).tolist(),'dominant',round(float(hz[np.argmax(z*(hz>30))]),2))
    m=np.array([b['mode'] for b in log])
    amps=np.array(amps)
    db=[20*np.log10(amps[m==k,j].min()/max(1,amps[m!=k,j].max())) for j,k in enumerate('AB')]
    print('worst separation dB',np.round(db,2).tolist(),flush=True)
    return 'pass' if min(db)>=12 and abs(x).max()<32767 else 'check'
if __name__=='__main__' and sys.argv[1:]==['--374-26']:
    with board() as dev:
        dev.setTimeouts(4000,4000)
        for ka,kb,order in [(16,10,'-AB-BA'),(10,16,'-BA-AB')]:
            status=take(dev,1,ka,kb,order)
            if status=='short':status=take(dev,1,ka,kb,order)
            if status!='pass':break
