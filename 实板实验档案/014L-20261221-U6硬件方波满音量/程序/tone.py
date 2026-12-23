"""012B only. U4 standard table, bank 7. C inputs. Pace only in idle."""
import csv,json,time,sys,wave
from pathlib import Path
import numpy as np
from capture import capture
import step as w

out=Path(__file__).resolve().parents[1]/'记录'
def frame(s,delay):
    st=lambda v:w.state(v,s)
    return (st(w.IDLE)+st(w.READ)+b'\x83'+st(w.CLOCK)+st(w.READ)+st(w.IDLE)
        +st(w.NEXT)+st(w.SETUP)+st(w.WRITE)+st(w.SETUP)+st(w.NEXT)
        +st(w.IDLE)+w.state(w.IDLE,0)+bytes([143,delay-1,0])+st(w.IDLE))

def measure(dev,p,segments):
    initial=w.run(dev,[],lambda r:None)
    if initial>>5!=7:raise RuntimeError(f'Unexpected bank {initial:02X}')
    (p/'initial.txt').write_text(f'{initial:02X}')
    x=initial
    def block(s,delay,n,path):
        nonlocal x
        r=w.send(dev,frame(s,delay)*n,n)
        path.write_bytes(r)
        for i,a in enumerate(r):
            if a!=x:raise ValueError(f'{i} got {a:02X} expected {x:02X}')
            x=w.advance(x,s)
    # Only issue one transition without readback of its result. Next frame reads RAM.
    if x!=0xe0: block(1,64,32-(x&31),p/'align.bin')
    log=[]
    with capture(p/'capture.wav') as start:
        time.sleep(.32)
        for j,(label,s,d,n) in enumerate(segments):
            t=time.perf_counter()
            block(s,d,n,p/f'{j}.bin')
            u=time.perf_counter()
            print(label,n,round(u-t,3),round(n/(u-t),1),hex(x),flush=True)
            log.append(dict(label=label,step=s,delay=d,n=n,t=t-start,u=u-start))
            (p/'log.json').write_text(json.dumps(log,indent=2))
            time.sleep(.09)
        time.sleep(.32)
    last=w.run(dev,[],lambda r:None)
    if x!=last:raise ValueError((last,x))
    (p/'final.txt').write_text(f'{last:02X}')

def analyse(p):
    with wave.open(str(p/'capture.wav')) as wav:
        assert wav.getparams()[:3]==(2,2,48000)
        x=np.frombuffer(wav.readframes(wav.getnframes()),'<i2').reshape(-1,2).astype(float)
    print('samples',len(x),'peak',abs(x).max(axis=0),'clipped',int((abs(x)>=32767).sum()))
    for row in json.loads((p/'log.json').read_text()):
        y=x[round((row['t']+.1)*48000):round((row['u']-.08)*48000)]
        hz=np.fft.rfftfreq(131072,1/48000)
        for ch in range(2):
            v=y[:,ch]-y[:,ch].mean()
            a=abs(np.fft.rfft(v*np.hanning(len(v)),131072))*4/len(v)
            peaks=np.where((a[1:-1]>a[:-2])&(a[1:-1]>a[2:])&(hz[1:-1]>40))[0]+1
            keep=[]
            for k in peaks[np.argsort(-a[peaks])]:
                if all(abs(hz[k]-hz[h])>12 for h in keep):keep.append(k)
                if len(keep)==5:break
            print(row['label'],ch,round(float(v.std()),2),[(round(float(hz[k]),1),round(float(a[k]),1)) for k in keep])
if __name__=='__main__' and sys.argv[1:]==['--step-26']:
    import ftd2xx as ft
    ports=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    target,=[t for t in ports if t['location']==26 and t['type']==8 and t['id']==0x04036014 and not t['flags']&1]
    dev=ft.open(target['index'])
    try:
        if any(dev.getDeviceInfo()[k]!=target[k] for k in ('type','serial','description','id')):raise IOError('changed')
        dev.setTimeouts(4500,4500)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        try:
            time.sleep(.05)
            dev.setLatencyTimer(2)
            dev.purge()
            if w.send(dev,w.C_INPUT+w.state(w.IDLE,0)+b'\x8a\x97\x8d\x86\x1d\x00\xaa',2)!=b'\xfa\xaa':raise IOError('sync')
            p=out/str(time.time_ns())
            p.mkdir()
            print(p,flush=True)
            measure(dev,p,[(f'step{s}',s,16,6144 if s else 3456) for s in (0,1,2,3,4,2,0)])
        finally:dev.write(w.C_INPUT+w.state(w.IDLE,0)+b'\x87')
    finally:dev.close()
    analyse(p)
