"""Real-board single-voice envelopes. Reuse 014C checked FT232H sequence."""
import argparse,time,json
import numpy as np
import bench
from bench import b,w,runner
# 014C calibration (mean of map1, map2); relative attenuation in dB
codes=np.array([172,174,176,178,180,182,184,186,188,191,194,197,201,211,232])
db=np.array([-46.32,-43.59,-39.28,-36.175,-32.77,-30.19,-26.265,-25.14,-23.05,-21.325,-19.175,-18.135,-16.11,-14.24,-13.175])
def envelope(high=211,low=174):
    attack=np.linspace(low,high,24)
    decay=np.interp(np.linspace(np.interp(high,codes,db),np.interp(low,codes,db),260),db,codes)
    return np.rint(np.r_[attack, np.full(40,high),decay,np.full(40,low)]).astype(int)
def items(mode):
    if mode in ('slow','shaped'):return []
    if mode=='music':return [(20,211),(16,211),(13,211),(16,211)]
    if mode=='quiet':return [(16,201),(16,201),(16,201),(16,201)]
    if mode=='control':return [(0,211),(16,211),(0,211),(16,211)]
    raise ValueError(mode)
def phrase(rep,high):
    data=[]
    ref=[]
    p=np.repeat(np.arange(32,dtype=np.uint8),rep or 16).tobytes()+bytes(1)
    if rep==0:p=bytes(len(p))
    packet=b.LUT[np.frombuffer(p,np.uint8)].tobytes()
    back=np.repeat(np.frombuffer(p,np.uint8),2).tobytes()
    prev=None
    for v in envelope(high):
        if v!=prev:
            data.append(runner.volume(int(v))+w.state(w.READ,0)+b'\x83'+w.state(w.IDLE,0))
            ref.append(bytes(1))
        data.append(packet)
        ref.append(back)
        prev=v
    return b''.join(data),b''.join(ref)
def stream(dev,p,it):
    mode=(p/'mode.txt').read_text()
    plans={key:phrase(*key) for key in set(it)}
    log=[]
    def move(a,v):
        c=bench.ramp(a,v,2.5)
        d=bytearray()
        t=clock()
        ticks=[]
        due=t
        for i,g in enumerate(c):
            wait=due-clock()
            if wait>0:time.sleep(wait)
            ticks.append(clock())
            r=w.send(dev,runner.volume(g)+w.state(w.READ,0)+b'\x83'+w.state(w.IDLE,0),1)
            if r!=b'\0':raise IOError('SRAM changed')
            d+=r
            delay=.0025
            if mode=='shaped':delay=.008 if 75<=g<=136 else .001
            if mode=='slow':delay=.006
            due+=delay
        (p/f'{len(log)}.read').write_bytes(d)
        log.append(dict(t=t,u=clock(),kind='ramp',start=a,v=v,times=ticks))
    with b.capture(p/'capture.wav') as base:
        clock=lambda:time.perf_counter()-base
        time.sleep(.35)
        move(0,174)
        time.sleep(.65)
        for rep,high in it:
            data,ref=plans[rep,high]
            t=clock()
            raw=w.send(dev,data,len(ref))
            u=clock()
            (p/f'{len(log)}.read').write_bytes(raw)
            if raw!=ref:raise IOError('phase readback mismatch')
            log.append(dict(t=t,u=u,kind='note',rep=rep,high=high))
            time.sleep(.18)
        move(174,0)
        time.sleep(1.15 if it else 3.5)
    (p/'log.json').write_text(json.dumps(log,indent=2))
def analyze(p):
    x,log=b.audio(p)
    assert len(x)/48000-log[-1]['u']>1
    rows=[]
    for j,r in enumerate(log):
        t,u=r['t'],r['u']
        y=x[round((t-.015)*48000):round((u+.06)*48000)]
        row=dict(**r,peak=int(abs(y).max()),clips=int((abs(y)>=32767).sum()))
        if r['kind']=='note':
            f=6500/(r['rep'] or 16)
            def block(i):
                a=round(48000*(t+(u-t)*i/364))
                # Fixed duration within a note, approximate cycle position.
                z=x[a:a+round((u-t)*48000*32/364),0]
                h=np.hanning(len(z))
                power=2*abs(np.fft.rfft((z-z.mean())*h))**2/(len(z)*(h@h)*32768**2)
                hz=np.fft.rfftfreq(len(z),1/48000)
                def band(lo,hi):return round(float(10*np.log10(power[(hz>=lo)&(hz<hi)].sum()+1.e-20)),2)
                return [band(f-35,f+35),band(2000,5000),band(20,200),band(200,20000)]
            row['windows']=[block(i) for i in [28,85,140,196,252,308]]
        print(j,row['peak'],row['clips'],row.get('windows',''))
        rows.append(row)
    (p/'note.json').write_text(json.dumps(rows,indent=1))
    return rows
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['control','music','quiet','slow','shaped'])
    ap.add_argument('--dual-26',action='store_true',required=True)
    mode=ap.parse_args().mode
    b.stream=stream
    analyze(b.play(mode,items(mode)))
