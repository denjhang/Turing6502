import dual as b
import numpy as np
import json, time, argparse
from volume_commands import volume_commands,verify
w=b.w

def volume(v,selected=True):
    seq=volume_commands(v)
    assert verify(seq,0)==[v]
    if not selected:
        # Pulse CS# but keep WR# high throughout.
        seq=seq.replace(bytes([128,136,255]),bytes([128,168,255]))
    return seq

def gain(dev,v):
    r=w.send(dev,volume(v)+b'\x81',1)
    if r!=b'\xe8':raise IOError('D idle '+r.hex())

def stream(dev,p,rows):
    log=[]
    payloads=[]
    for v,on,a in rows:
        sig=b.LUT[np.frombuffer(a,np.uint8)].tobytes()
        # read RAM[0] after volume and before any change of address
        payloads.append(volume(v,on)+w.state(w.READ,0)+b'\x83'+w.state(w.IDLE,0)+sig)
    with b.capture(p/'capture.wav') as start:
        time.sleep(.25)
        for j,((v,on,a),packet) in enumerate(zip(rows,payloads)):
            t=time.perf_counter()-start
            raw=w.send(dev,packet,1+2*len(a))
            if len(a)==1:
                time.sleep(.25)
            u=time.perf_counter()-start
            (p/f'{j}.addr').write_bytes(a)
            (p/f'{j}.read').write_bytes(raw)
            errors=sum(int(np.count_nonzero(np.frombuffer(raw,np.uint8)[k::2]!=np.frombuffer(a,np.uint8))) for k in [1,2])+int(raw[0]!=0)
            log.append(dict(v=v,selected=on,n=len(a),t=t,u=u,errors=errors))
            (p/'log.json').write_text(json.dumps(log,indent=2))
            print(v,on,round(u-t,3),errors,flush=True)
            if errors:raise IOError('RAM data')
            time.sleep(.04)
        time.sleep(.22)

b.gain=gain
b.stream=stream
def rows(mode):
    rep=16
    tone=np.repeat(np.arange(32,dtype=np.uint8),rep).tobytes()
    if mode=='hold':
        return [(v,True,tone*160+bytes(1)) for v in [64,128,192,255,128,0] for _ in range(3)]
    if mode=='compare':
        return [(v,True,bytes(1)) for v in [0,240,128,248,128,252,128,254,128,255,128,254,128,255,128,255,255,254,255,0,254,0,192,0,128,0]]
    if mode=='static':
        return [(v,on,bytes(1)) for v,on in [(0,True),(255,False),(0,False),(64,True),(128,True),(192,True),(255,True),(0,False),(128,True),(0,True),(255,True),(0,True),(0,True)]]
    if mode=='midpoint':
        return [(v,on,bytes(65001)) for v,on in [(0,True),(255,False),(0,False),(64,True),(128,True),(192,True),(255,True),(0,False),(128,True),(0,True),(255,True),(0,True),(0,True)]]
    if mode.startswith('scan'):
        start=int(mode[4:])*64
        return [(v,True,tone*26+bytes(1)) for v in range(start+63,start-1,-1)]
    if mode=='pilot':
        return [(v,on,tone*192+bytes(1)) for v,on in [(0,True),(255,False),(64,True),(128,True),(255,True),(0,False),(128,True),(64,True),(0,True)]]
    if mode=='stairs':
        return [(v,True,tone*110+bytes(1)) for v in [255,128,64,32,16,8,4,2,1,0,1,2,4,8,16,32,64,128,255]]
    raise ValueError(mode)

def analyze(p):
    x,log=b.audio(p)
    for j,r in enumerate(log):
        a,u=r['t'],r['u']
        lo,hi=(a+.014,a+.053) if 1<r['n']<20000 else (a+.05,u-.04)
        y=x[round(48000*lo):round(48000*hi)]
        border=x[round(48000*(a-.028)):round(48000*(a+.034))]
        r['clip_count']=int(np.sum(abs(y)>=32767))
        r['edge_peak']=int(np.max(abs(border)))
        n=len(y)
        win=np.hanning(n)
        f=np.fft.rfftfreq(n,1/48000)
        z=2*np.abs(np.fft.rfft((y-y.mean(0))*win[:,None],axis=0))**2/(n*(win@win)*32768**2)
        def band(lo,hi):
            return np.round(10*np.log10(z[(f>=lo)&(f<=hi)].sum(0)+1e-18),2).tolist()
        r['tone']=band(360,455) if r['n']<20000 else band(389,424)
        r['mid']=band(2000,5000)
        r['peakHz']=np.round(f[np.argmax(z*(f>180)[:,None],axis=0)],1).tolist()
        print(j,r['v'],'WR' if r['selected'] else 'hold',r['tone'],r['mid'],r['peakHz'],r['edge_peak'],r['clip_count'])
    (p/'levels.json').write_text(json.dumps(log,indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--dual-26',action='store_true',required=True)
    ap.add_argument('mode',choices=['pilot','stairs','midpoint','static','compare','hold','scan0','scan1','scan2','scan3'])
    args=ap.parse_args()
    analyze(b.play(args.mode,rows(args.mode)))

