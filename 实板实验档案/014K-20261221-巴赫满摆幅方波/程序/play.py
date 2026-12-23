"""014K. Square wave. Four voices mixed before quantization on the 014F buffered board. No soundcard playback."""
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
            tone=np.where(np.sin(phase)>=0,1.0,-1.0)
            out[a:z,j]=tone*envelope*2.65*(vel/92)**.58
    if save:
        with open(root/'notes.csv','w',newline='') as f:
            w=csv.writer(f);w.writerow(['slot','on','key_up','pitch','velocity','stop']);w.writerows(sorted(rows,key=lambda x:x[1]))
    out[-round(fs*.05):]*=np.linspace(1,0,round(fs*.05))[:,None]
    assert np.max(abs(out))<3
    # Mix first. A pulse uses the real square table end points, the saw
    # table provides intermediate levels for the envelope and the chord.
    mono=out.sum(axis=1)
    unit=fs//1000
    m=np.arange(0,len(mono),unit)
    peak=np.maximum.reduceat(abs(mono),m)
    env=np.maximum.reduce(np.lib.stride_tricks.sliding_window_view(np.pad(peak,(75,8)),84),axis=1)
    gain=np.minimum(4.0,3.5/np.maximum(env,1e-12))
    gain=np.convolve(np.pad(gain,(4,4),mode='edge'),np.ones(9)/9,mode='valid')
    sig=mono*np.interp(np.arange(len(mono)),m,gain)
    assert abs(sig).max()<=3.5000001
    sig=np.clip(sig,-3.5,3.5)
    code=sig+127.5
    fade=np.linspace(0,1,round(fs*.08))
    code[:len(fade)]=128+(code[:len(fade)]-128)*fade
    code[-len(fade):]=128+(code[-len(fade):]-128)*fade[::-1]
    # Use four sub-samples per PCM frame, with error feedback.
    delta=np.diff(np.rint(np.cumsum(np.repeat(code,4))).astype(np.int64),prepend=np.int64(0))
    assert delta.min()==124 and delta.max()==131
    table=np.frombuffer(b.ROM[:256],np.uint8)
    lut=np.array([144,68,72,76,80,84,88,128],np.uint8)
    assert np.array_equal(table[lut],np.arange(124,132))
    idx=lut[delta-124]
    idx[delta==128]=0
    assert np.array_equal(table[idx],delta) and idx[-1]==0
    stat=dict(duration=dur,low=int(delta.min()),high=int(delta.max()),hist=np.bincount(delta-124).tolist(),rms=np.sqrt(np.mean(sig**2)))
    print(stat,flush=True)
    if save:(root/f'square-{dur}.json').write_text(json.dumps(stat,indent=2))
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



