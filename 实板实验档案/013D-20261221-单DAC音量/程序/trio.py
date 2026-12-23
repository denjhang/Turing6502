"""013 | WSG Phase Step 040 only, U4 TEST8x32 + U6 STEP0-7, I2C OFF."""
import argparse, hashlib, json, time, wave
from pathlib import Path
import numpy as np
from capture import capture
import step as w

ROOT=Path(__file__).resolve().parents[1]
ROM=(ROOT/'ROM/U4_SST39SF040_TEST8x32.bin').read_bytes()
if hashlib.sha256(ROM).hexdigest()!='26d1387ab046e06ad5395ccf3fb93dcbab93f843163627ccdb5d9d51754477fb':
    raise ValueError('Unexpected local waveform file')
SINE=np.array(list(ROM[:32]))
def d(ctrl):
    if ctrl not in (248,120,88,56,40): raise ValueError(ctrl)
    return bytes([128,ctrl,255])

def write_only(v):
    # D3=1 inhibits U6. OE high before C drives. Disable RAM before releasing C.
    return d(248)*2+bytes([130,v,255])+d(120)*2+d(88)*3+d(120)*2+d(248)+w.C_INPUT+d(248)

def frame(v):
    # Sample SRAM before and after the CP rising edge. Leave CP high.
    return write_only(v)+d(120)+d(56)*3+b'\x83'+d(40)*2+d(56)*2+b'\x83'+d(120)+d(248)

LUT=np.frombuffer(b''.join(frame(j) for j in range(32)),np.uint8).reshape(32,-1)
def sample(dev,v):
    if w.send(dev,frame(v),2)!=bytes([v,v]): raise IOError('single SRAM write/read failed')

def stream(dev,p,rows):
    data=[LUT[np.frombuffer(a,np.uint8)].tobytes() for name,a,notes,gains in rows]
    log=[]
    with capture(p/'capture.wav') as start:
        time.sleep(.3)
        for j,(label,a,notes,gains) in enumerate(rows):
            t=time.perf_counter()
            r=w.send(dev,data[j],2*len(a))
            u=time.perf_counter()
            (p/f'{j}.addr').write_bytes(a)
            (p/f'{j}.read').write_bytes(r)
            errors=sum(int(np.count_nonzero(np.frombuffer(r,np.uint8)[k::2]!=np.frombuffer(a,np.uint8))) for k in (0,1))
            log.append(dict(label=label,t=t-start,u=u-start,n=len(a),notes=notes,gains=gains,errors=errors))
            (p/'log.json').write_text(json.dumps(log,indent=2))
            print(label,len(a),round(len(a)/(u-t)),errors,flush=True)
            if errors: raise IOError('readback mismatch')
            time.sleep(.055)
        time.sleep(.28)

def audio(p):
    with wave.open(str(p/'capture.wav')) as f:
        if f.getparams()[:3]!=(2,2,48000):raise IOError('capture format')
        x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2).astype(float)
    log=json.loads((p/'log.json').read_text())
    if len(x)<48000*log[-1]['u']: raise IOError('short capture')
    print('peak',abs(x).max(axis=0),'clips',int((abs(x)>=32767).sum()))
    return x,log

def pilot():
    return [('pilot',np.repeat(np.arange(32,dtype=np.uint8),16).tobytes()*280+b'\x00',[],[])]

def speed(p):
    x,log=audio(p)
    row=log[0]
    y=x[round(48000*(row['t']+.08)):round(48000*(row['u']-.065))]
    z=abs(np.fft.rfft((y-y.mean(0))*np.hanning(len(y))[:,None],524288,axis=0))*4/len(y)
    hz=np.fft.rfftfreq(524288,1/48000)
    for j in range(2):
        k=np.argmax(z[:,j]*(hz>100))
        print('pilot',j,hz[k],z[k,j],hz[k]*512)
    k=np.argmax(z[:,0]*(hz>100))
    return hz[k]*512

def play(rows):
    import ftd2xx as ft
    ports=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    target,=[t for t in ports if t['location']==26 and t['type']==8 and t['id']==0x04036014 and not t['flags']&1]
    p=ROOT/'记录'/str(time.time_ns())
    p.mkdir(parents=True)
    print(p,flush=True)
    dev=ft.open(target['index'])
    try:
        if any(dev.getDeviceInfo()[k]!=target[k] for k in ('type','serial','description','id')):raise IOError('changed')
        dev.setTimeouts(7000,7000)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        try:
            time.sleep(.05)
            dev.setLatencyTimer(2)
            dev.purge()
            if w.send(dev,w.C_INPUT+w.state(w.IDLE,0)+b'\x8a\x97\x8d\x86\x1d\x00\xaa',2)!=b'\xfa\xaa':raise IOError('sync')
            checks=[]
            initial=w.run(dev,[],checks.append)
            (p/'preflight.json').write_text(json.dumps(checks))
            idle=w.send(dev,w.state(w.IDLE,0)+b'\x81\x83'*16,32)
            (p/'idle.txt').write_text(idle.hex())
            if idle!=b'\xe8\xff'*16:raise IOError('unexpected idle '+idle.hex())
            if w.send(dev,w.state(w.READ,0)+w.state(w.CLOCK,0)+b'\x83'+d(120)*8+d(248)*8,1)!=bytes([initial]):
                raise IOError('unexpected RAM')
            try:
                for v in (0,1,16,17,0):sample(dev,v)
                stream(dev,p,rows)
            finally:
                sample(dev,0)
                r=w.send(dev,write_only(initial)+d(120)*4+d(56)*8+b'\x83'+d(120)*4+d(248)*8,1)
                (p/'restore.txt').write_text(f'{initial:02X} -> {r.hex()}')
                if r!=bytes([initial]):raise IOError('RAM restore')
        finally:dev.write(w.C_INPUT+w.state(w.IDLE,0)+b'\x87')
    finally:dev.close()
    return p

CHORDS=[('C',(60,64,67)),('Am',(57,60,64)),('F',(53,57,60)),('G',(55,59,62)),('C',(60,64,67))]

def voice(t,hz,amp,shape,method):
    # 8 available DAC codes. Use matching addresses on the U4 sine page.
    phi=t*hz
    src=(np.sin(2*np.pi*phi) if shape=='sine' else np.where(phi%1<.5,1.,-1.))
    step=3 if method=='density' else 1
    total=np.rint(np.cumsum(3*amp*src/step))
    code=128+step*np.diff(total,prepend=0).astype(int)
    if code.min()<124 or code.max()>131:raise ValueError('range')
    inverse=np.array([np.flatnonzero(SINE==v)[0] for v in range(124,132)],np.uint8)
    return inverse[code-124]

def sequence(mode,rate,gains,shape,method):
    controls=mode=='levels'
    dur=.78 if controls else 1.32
    t=np.arange(round(dur*rate/3))*3/rate
    rows=[]
    for j,(label,midi) in enumerate([CHORDS[0]]*3 if controls else CHORDS):
        freqs=[440*2**((n-69)/12) for n in midi]
        levels=list(gains)
        if controls:
            if j==1:levels[1]*=.5
            label=['reference','half-E','restore'][j]
        samples=[]
        for k,(f,g) in enumerate(zip(freqs,levels)):
            age=np.maximum(t-(0 if controls else .009*k),0.)
            if controls:
                env=np.minimum(1,age/.012)*np.clip((dur-t)/.012,0,1)
            else:
                env=np.minimum(1,age/.004)*(.64*np.exp(-age/.14)+.36*np.exp(-age/.57))*np.clip((dur-t)/.16,0,1)
            samples.append(voice(age,f,g*env,shape,method))
        a=np.stack(samples,axis=1).tobytes()+bytes(3)
        rows.append((label,a,freqs,levels))
    return rows

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--step-26',action='store_true',required=True)
    ap.add_argument('mode',choices=['pilot','levels','piano'])
    ap.add_argument('--shape',choices=['sine','square'],default='sine')
    ap.add_argument('--method',choices=['graded','density'],default='density')
    ap.add_argument('--gains',type=float,nargs=3)
    ap.add_argument('--master',type=float,default=1.)
    ap.add_argument('--rate',type=float,default=208125)
    args=ap.parse_args()
    gains=args.gains or ([.72]*3 if args.mode=='levels' else [.82,.63,.75])
    if not all(0<=g<=1 for g in gains+[args.master]) or not 180000<=args.rate<=220000:ap.error('gain or rate')
    rows=pilot() if args.mode=='pilot' else sequence(args.mode,args.rate,[g*args.master for g in gains],args.shape,args.method)
    p=play(rows)
    (p/'args.json').write_text(json.dumps(vars(args),indent=2))
    if args.mode=='pilot':speed(p)
    else:audio(p)
