"""014J. Four voices mixed before quantization on the 014F buffered board. No soundcard playback."""
import argparse,csv,time,json,hashlib
import numpy as np
import score,dual as b
from pathlib import Path
root=score.root
def assign():
    lanes=[[] for _ in range(4)]
    # Spread the single five-note attack: anticipate lower G by 52 ms.
    score4=sorted((t-40/768 if key==55 and round(t*768)==72556 else t,end,key,v)
                  for t,end,key,v in score.read())
    for t,end,key,v in score4:
        def cost(q):
            if not q:return -1
            a,e,k,_,stop=q[-1]
            return (max(0,e-t)*2+max(0,.088-(t-a))*100+
                    abs(key-k)*.003+min(.13,max(0,stop-t)))
        lane=min(lanes,key=cost)
        if lane:lane[-1][4]=min(t,lane[-1][4])
        lane.append([t,end,key,v,end+.14])
    return lanes
def render(fs,dur,save=False):
    lanes=assign()
    out=np.zeros((round(fs*dur),4))
    rows=[]
    for j,lane in enumerate(lanes):
        for t,end,key,vel,stop in lane:
            rows.append([j,t,end,key,vel,stop])
            if t>=dur:continue
            a,z=round(fs*t),min(len(out),round(stop*fs))
            u=np.arange(z-a)/fs
            f=440*2**((key-69)/12)
            phase=2*np.pi*f*u
            attack=np.sin(np.minimum(u/.0038,1)*np.pi/2)**2
            release=np.maximum(0,np.minimum((stop-t-u)/.012,1))**2
            release*=np.exp(-np.maximum(0,u-(end-t))/.039)
            tau=1.62*(261.63/f)**.26
            envelope=attack*release*(.35*np.exp(-u/.115)+.65*np.exp(-u/tau))
            tone=(np.sin(phase)+.155*np.sin(2*phase)*np.exp(-u/.25)+.075*np.sin(3*phase)*np.exp(-u/.105))
            out[a:z,j]=tone*envelope*2.65*(vel/92)**.58
    if save:
        with open(root/'notes.csv','w',newline='') as f:
            w=csv.writer(f);w.writerow(['slot','on','key_up','pitch','velocity','stop']);w.writerows(sorted(rows,key=lambda x:x[1]))
    out[-round(fs*.05):]*=np.linspace(1,0,round(fs*.05))[:,None]
    assert np.max(abs(out))<3
    # Mix before quantizing. The former slot average is sum(out)/4.
    mono=out.sum(axis=1)
    unit=fs//1000
    # Look ahead 6 ms, hold peaks for 48 ms. Interpolate attenuation by sample.
    m=np.arange(0,len(mono),unit)
    peak=np.maximum.reduceat(np.abs(mono),m)
    cover=np.lib.stride_tricks.sliding_window_view(np.pad(peak,(48,6)),55).max(1)
    gain=np.minimum(1.0,2.98/np.maximum(cover,1e-12))
    gain=np.convolve(np.pad(gain,(3,3),mode="edge"),np.ones(7)/7,mode="valid")
    mono4=mono*np.interp(np.arange(len(mono)),m,gain)
    assert np.max(abs(mono4))<3
    print('before RMS',np.sqrt(np.mean((mono/4)**2)),'after',np.sqrt(np.mean(mono4**2)),'peak',abs(mono4).max(),'limited blocks',np.mean(gain<.99999),flush=True)
    if save:
        (root/('mix-'+str(dur)+'.json')).write_text(json.dumps(dict(duration=dur,previousRMS=np.sqrt(np.mean((mono/4)**2)),newRMS=np.sqrt(np.mean(mono4**2)),peak=abs(mono4).max(),limitedFraction=np.mean(gain<.99999)),indent=2))
    total=np.rint(np.cumsum(np.repeat(mono4,4))).astype(np.int32)
    delta=np.diff(total,prepend=np.int32(0))
    assert delta.min()>=-3 and delta.max()<=3
    lut=np.array([np.flatnonzero(b.SINE==k)[0] for k in range(125,132)],dtype=np.uint8)
    idx=lut[delta+3]
    assert np.all(b.SINE[idx]==delta+128) and idx[-1]==0
    return idx
def stream(dev,p,items):
    fs,packets,level=items
    def ramp(a,z):
        for g in range(a,z,1 if z>a else -1):
            b.gain(dev,g)
            time.sleep(.001)
        b.gain(dev,z)
    log=[]
    reads=[]
    with b.capture(p/'capture.wav') as start:
        ramp(0,level)
        time.sleep(.24)
        for i,(a,cmd) in enumerate(packets):
            t=time.perf_counter()-start
            if dev.write(cmd)!=len(cmd):raise IOError('short write')
            data=dev.read(len(a)*2)
            u=time.perf_counter()-start
            if len(data)!=2*len(a) or data[::2]!=a or data[1::2]!=a:
                (p/'failed.read').write_bytes(data)
                raise IOError('SRAM mismatch or short read')
            reads.append(data)
            log.append(dict(i=i,t=t,u=u,count=len(a),rate=round(len(a)/(u-t)/4,1)))
            if i%5==0:print(i,log[-1]['rate'],flush=True)
        for r,data in zip(log,reads):r['readsha']=hashlib.sha256(data).hexdigest()
        (p/'log.json').write_text(json.dumps(dict(fs=fs,level=level,log=log),indent=1))
        time.sleep(.15)
        ramp(level,0)
        time.sleep(.75)
    (p/'index.bin').write_bytes(b''.join(x[0] for x in packets))
    print('rate',sum(r['count'] for r in log)/(log[-1]['u']-log[0]['t'])/4)
def perform(args):
    dur=118 if args.mode=='full' else 10
    idx=render(args.fs,dur,True)
    print('rendered',len(idx),'slots',flush=True)
    if not args.dual_26:return
    packets=[]
    for j in range(0,len(idx),4*args.fs):
        a=idx[j:j+4*args.fs]
        packets.append((a.tobytes(),b.LUT[a].tobytes()+b'\x87'))
    b.stream=stream
    p=b.play(args.mode,(args.fs,packets,255))
    print(p)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['intro','full'])
    ap.add_argument('--fs',type=int,default=51800)
    ap.add_argument('--dual-26',action='store_true')
    perform(ap.parse_args())


