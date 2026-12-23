"""014F buffered midpoint. Use --dual-26 after checking physical board. No EEPROM writes."""
import time, json, argparse
import numpy as np
import runner
b=runner.b
w=b.w
tone=np.repeat(np.arange(32,dtype=np.uint8),16).tobytes()
def plan(mode):
    if mode in ('down','up'):
        codes=[255,232,211,201,192,184,176,168,160,144,128,64,32,16,8,4,2,1,0]
        if mode=='up': codes.reverse()
        return [(0,0,0,.36),(192,2.5,0,.48)]+[(v,2.5,92,.024) for v in codes]+[(0,2.5,0,.70)]
    if mode in ('map1','map2','match'):
        codes=[232,211,201,197,194,191,188,186,184,182,180,178,176,174,172]
        if mode=='map2': codes=codes[::-1]
        if mode=='match': codes=[200,190,185,183,182,181,179,177,179,181,182,183,185,190,200]
        return [(0,0,0,.29),(192,2.5,0,.53)]+[(v,1.5,104,.025) for v in codes]+[(176,1.5,0,.34),(0,2.5,0,1.1)]
    if mode in ('edges','reverse'):
        items=[(0,0,0,.4)]
        for delay in ([0,1.5,.5,0] if mode=='edges' else [.5,0,1.5,.5]):
            items += [(192,delay,0,.49),(0,delay,0,.65)]
        return items
    if mode in ('rise','fall'):
        codes=[112,120,128,132,136,140,144,148,152,156,160,168,176,184,192,200,208,216,224,232,240,248,255]
        return [(0,0,0,.22)]+[(v,1,84,.025) for v in (codes if mode=='rise' else codes[::-1])]+[(0,1,0,.65)]
    if mode=='rest':
        return [(0,0,0,.65),(192,2.5,0,.53),(200,1.5,104,.04),(176,1.5,0,2),(0,2.5,0,4)]
    raise ValueError(mode)
def ramp(a,v,interval):
    if not interval or a==v: return [v]
    s=1 if v>a else -1
    return list(range(a+s,v+s,s))
def stream(dev,p,items):
    log=[]
    gains=[runner.volume(j)+w.state(w.READ,0)+b'\x83'+w.state(w.IDLE,0) for j in range(256)]
    waves={k:b.LUT[np.frombuffer(tone*k+bytes(1),np.uint8)].tobytes() for k in {it[2] for it in items} if k}
    prev=0
    with b.capture(p/'capture.wav') as start:
        clock=lambda:time.perf_counter()-start
        time.sleep(.25)
        for j,(v,ms,k,hold) in enumerate(items):
            codes=ramp(prev,v,ms)
            sent=[]
            reads=bytearray()
            t=clock()
            for n,c in enumerate(codes):
                if ms and n:
                    wait=t+n*ms*.001-clock()
                    if wait>0:time.sleep(wait)
                sent.append(clock())
                r=w.send(dev,gains[c],1)
                reads.extend(r)
                if r!=b'\0':raise IOError('SRAM changed during level change')
            a=clock()
            if k:
                q=w.send(dev,waves[k],2*(512*k+1))
                if q[::2]!=tone*k+bytes(1) or q[1::2]!=q[::2]:raise IOError('SRAM wave mismatch')
                reads.extend(q)
            end=clock()
            time.sleep(hold)
            u=clock()
            (p/f'{j}.read').write_bytes(reads)
            log.append(dict(prev=prev,v=v,ms=ms,cycles=k,hold=hold,t=t,a=a,end=end,u=u,times=sent))
            (p/'log.json').write_text(json.dumps(log))
            prev=v
        time.sleep(.22)
def run(mode):
    b.stream=stream
    p=b.play(mode,plan(mode))
    print('saved',p,flush=True)
    analyze(p)
def metrics(x):
    n=len(x)
    f=np.fft.rfftfreq(n,1/48000)
    h=np.hanning(n)
    p=2*abs(np.fft.rfft((x-x.mean(0))*h[:,None],axis=0))**2/(n*(h@h)*32768**2)
    band=lambda l,u:10*np.log10(p[(f>=l)&(f<u)].sum(0)+1e-20)
    return {k:np.round(band(l,u),2).tolist() for k,l,u in [('audio',20,20000),('tone',380,440),('mid',2000,5000),('bass',20,200),('body',200,20000)]}
def analyze(p,verbose=True):
    x,log=b.audio(p)
    if len(x)/48000-log[-1]['u']<.10:raise IOError('Incomplete WAV')
    def window(t,u):return x[round(48000*t):round(48000*u)]
    out=[]
    for j,r in enumerate(log):
        a,t,u,end=[r[k] for k in ('a','t','u','end')]
        edge=window(t-.018,a+(.13 if not r['cycles'] else .014))
        peak=round(abs(edge).max())
        clips=int((abs(edge)>=32767).sum())
        if r['cycles']:
            y=window(a+.055,end-.033)
        else:
            y=window(u-.17,u-.02)
        m=metrics(y)
        m.update(v=r['v'],prev=r['prev'],ms=r['ms'],duration=round((a-t)*1000,2),peak=peak,clips=clips,steady_clips=int((abs(y)>=32767).sum()))
        if not r['cycles']:
            energy=window(t-.018,a+.18)/32768
            freq=np.fft.rfftfreq(len(energy),1/48000)
            watts=2*abs(np.fft.rfft(energy,axis=0))**2/len(energy)
            for k,l in [('energy',20),('energy200',200)]:
                m[k]=np.round(10*np.log10(watts[(freq>=l)&(freq<20000)].sum(0)/48000+1e-20),2).tolist()
        out.append(m)
        if verbose:print(j,r['v'],r['ms'],m['duration'],peak,clips,*[m[k][0] for k in ['audio','tone','mid']],m.get('energy200',[''])[0])
    (p/'metrics.json').write_text(json.dumps(out,indent=1))
    return out
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['down','up','map1','map2','match','rest'])
    ap.add_argument('--dual-26',action='store_true',required=True)
    run(ap.parse_args().mode)

