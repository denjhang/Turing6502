"""WSG Wave ROM 040 only. D7 must select SRAM, never the writeback ROM."""
from bridge import OUT,board,capture,send,frame,d
import sys,time,json,hashlib
from pathlib import Path
import numpy as np
import wave

rom=next((OUT.parent/'05-ROM').glob('*.bin')).read_bytes()
if hashlib.sha256(rom).hexdigest()!='63195357a4794bdeb0a933846c8b03f2c44e07efd04b0f1cfd6254af9c9ce0c1':
    raise ValueError('Unexpected ROM')
def take(dev,mode,segments):
    path=OUT/(mode+'-'+str(time.time_ns()))
    path.mkdir()
    packets={}
    for on in [False,True]:
        for i in range(256):
            cmd=frame(i)
            if not on: cmd=cmd.replace(d(32),d(48))
            packets[on,i]=cmd+bytes([143,13,0])
    seq=[b''.join(packets[on,i] for i in a) for name,on,a in segments]
    log=[]
    with capture(path/'capture.wav') as start:
        time.sleep(.25)
        for j,(name,on,a) in enumerate(segments):
            if mode!='tune' or j==0:
                if send(dev,frame(129),2)!=b'\x81\x81':raise IOError('center')
                time.sleep(.06)
            t=time.perf_counter()
            r=send(dev,seq[j],len(a)*2)
            u=time.perf_counter()
            log.append(dict(name=name,on=on,t=t-start,u=u-start,n=len(a)))
            (path/'log.json').write_text(json.dumps(log,indent=2))
            (path/f'{j}.addr').write_bytes(a)
            (path/f'{j}.read').write_bytes(r)
            if r[::2]!=a or r[1::2]!=a:raise IOError('RAM mismatch')
        if send(dev,frame(129),2)!=b'\x81\x81':raise IOError('center')
        time.sleep(.28)
    return path

def inspect(path):
    log=json.loads((path/'log.json').read_text())
    with wave.open(str(path/'capture.wav')) as w:
        assert w.getparams()[:3]==(2,2,48000)
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    print(path.name,'samples',len(x),'peak',abs(x).max(axis=0),'clipped',int((abs(x)>=32767).sum()))
    hz=np.fft.rfftfreq(131072,1/48000)
    for j,l in enumerate(log):
        a=(path/f'{j}.addr').read_bytes()
        r=(path/f'{j}.read').read_bytes()
        assert len(a)==l['n'] and r[::2]==r[1::2]==a
        y=x[round((l['t']+.11)*48000):round((l['u']-.09)*48000)]
        if l['u']>len(x)/48000: print('short');break
        z=abs(np.fft.rfft((y-y.mean(axis=0))*np.hanning(len(y))[:,None],131072,axis=0))*4/len(y)
        pk=np.argmax(z*(hz[:,None]>40),axis=0)
        print(l['name'],round(l['u']-l['t'],3),'peak Hz',hz[pk].round(1),'amp',z[pk,[0,1]].round(1),'256Hz',z[abs(hz-256)<6].max(axis=0).round(1))

def challenge(k):
    # Restrict the intended signal to 124..130, score ALL eight banks on
    # the same point sequence. Choose before capture, using ROM data only.
    tab=np.frombuffer(rom[:256],np.uint8).reshape(8,32).astype(float)
    pool=np.flatnonzero(abs(tab[k]-127)<=3)
    rng=np.random.default_rng(900+k)
    candidates=rng.choice(pool,(500,32))
    v=np.abs(np.fft.rfft(tab[:,candidates],axis=-1)[:,:,1:])*np.sinc(np.arange(1,17)/32)
    v/=np.maximum(1e-9,np.linalg.norm(v,axis=-1,keepdims=True))
    scores=(np.delete(v,k,axis=0)*v[k]).sum(axis=-1).max(axis=0)
    return bytes((32*k+candidates[scores.argmin()]).astype(np.uint8))

def quiet_points():
    # Fold 32 phases into the central seven target codes of wave 0.
    return [min(range(32),key=lambda j:abs(rom[j]-127-3*np.sin(2*np.pi*i/32))) for i in range(32)]

def tune():
    table=quiet_points()
    score=[60,64,67,72,71,67,64,62,60,64,69,72,74,71,67,64,65,69,72,76,74,71,67,62,60]
    buf=bytearray()
    for j,note in enumerate(score):
        step=round(440*2**((note-69)/12)*(1<<20)/8205)
        for i in range(1475 if j<len(score)-1 else 3075):
            buf.append(table[((i*step)&0xfffff)>>15])
        buf.extend([0]*125)
    return bytes(buf)

if __name__=='__main__' and len(sys.argv)==3 and sys.argv[1]=='--wave-26' and sys.argv[2] in ('tone','quiet','bank','challenge','tune'):
    mode=sys.argv[2]
    if mode in ('tone','quiet'):
        table=range(32) if mode=='tone' else quiet_points()
        seq=[(name,on,bytes(table[(i*step)%32] for i in range(6400))) for name,on,step in
             [('hold1',False,1),('play1',True,1),('play2',True,2),('hold2',False,2),('play1b',True,1)]]
    elif mode=='tune':
        music=tune()
        seq=[('part'+str(i),True,music[i:i+6400]) for i in range(0,len(music),6400)]
    elif mode=='challenge':
        seq=[('test'+str(k),True,challenge(k)*200) for k in (6,0,3,7,1,4,2,5)]
    else:
        seq=[('wave'+str(k),True,bytes(range(k*32,k*32+32))*200) for k in range(8)]
    with board() as dev:
        dev.setTimeouts(4000,4000)
        path=take(dev,mode,seq)
    inspect(path)
