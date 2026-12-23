from stream import *
import json,wave as wav
import numpy as np
def run(dev,span):
    p=OUT/('gate'+str(span)+'-'+str(time.time_ns()))
    log=[]
    with capture(p.with_suffix('.wav')) as origin:
        time.sleep(.25)
        for k,(period,on) in enumerate([(16,0),(16,1),(8,1),(8,0),(16,1),(8,1)]):
            assert send(dev,frame(128),2)==bytes([128]*2)
            time.sleep(.09)
            values=bytes([128-span]*(period//2)+[128+span]*(period//2))*(4096//period)
            frames={v:(frame(v) if on else frame(v).replace(d(32),d(48)))+bytes([143,13,0]) for v in set(values)}
            cmd=b''.join(frames[v] for v in values)
            t=time.perf_counter()
            r=send(dev,cmd,len(values)*2)
            log.append(dict(start=t-origin,end=time.perf_counter()-origin,period=period,gate=on,span=span))
            p.with_suffix('.'+str(k)+'.bin').write_bytes(r)
            assert r[::2]==r[1::2]==values
        assert send(dev,frame(128),2)==bytes([128]*2)
        time.sleep(.25)
    p.with_suffix('.json').write_text(json.dumps(log))
    return check(p)
def check(p):
    log=json.loads(p.with_suffix('.json').read_text())
    with wav.open(str(p.with_suffix('.wav'))) as w:
        a=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    if len(a)/48000<log[-1]['end']:print('short');return None
    pk=abs(a).max()
    print('peak',pk)
    results=[]
    for j,row in enumerate(log):
        f=8204/row['period']
        v=a[round(48000*(row['start']+.08)):round(48000*(row['end']-.07)),0]
        t=np.abs(np.fft.rfft((v-v.mean())*np.hanning(len(v)),n=65536))*4/len(v)
        hz=np.fft.rfftfreq(65536,1/48000)
        k=np.argmax(t*(abs(hz-f)<6))
        noise=np.median(t[(abs(hz-f)>12)&(abs(hz-f)<90)])
        print(row['gate'],f,round(float(hz[k]),1),round(float(t[k]),1),round(float(noise),2),round(float(hz[np.argmax(t*(hz>40))]),1))
        results.append(t[k])
    return pk, min(results[1]/results[0],results[2]/results[3],results[4]/results[0],results[5]/results[3])
if __name__=='__main__' and sys.argv[1:]==['--page03-26']:
    with board() as dev:
        setup(dev)
        for span in (2,4,8,16):
            result=run(dev,span)
            if result is None:result=run(dev,span)
            if result is None or result[0]>5000 or result[1]>8:break
