import saw as s, numpy as np, json,sys
b=s.b
root=s.root
base=next(root.parent.glob("014N-*"))/"记录"/"1797844104845131400"
fs=168000
def read(file):return np.fromfile(base/file,np.uint8)[91*fs:95*fs].copy()
def run():
    addr=read("phase.bin")
    gain=read("gain.bin")
    rms=np.sqrt(np.mean(gain.astype(float).reshape(-1,168)**2,1))
    match=np.rint(np.interp(np.arange(len(gain)),np.arange(len(rms))*168+83.5,rms)).astype('u1')
    dc=np.full_like(addr,80)
    table=np.zeros((96,256,86),'u1')
    for x in range(64,96):
        for g in range(256):
            cmd=s.slot(x,g,'post')
            s.check(cmd,x,g)
            table[x,g]=np.frombuffer(cmd,'u1')
    s.b.stream=s.stream
    # 2 s per burst. Same addresses for F and G. Two 84 kHz slots.
    t=np.arange(2*fs,dtype=float)/fs
    single=64+np.floor(32*330*t).astype('i4')%32
    double=single.copy()
    double[1::2]=64+np.floor(32*494*t[1::2]).astype('i4')%32
    uniform=np.full(len(t),186,'u1')
    diff=np.tile(np.array([255,63],'u1'),fs)
    plan={'E':(single.astype('u1'),uniform),'F':(double.astype('u1'),uniform),'G':(double.astype('u1'),diff),'H':(np.full(len(t),80,'u1'),diff)}
    for key in sys.argv[2:]:
        a,v=plan[key]
        for trial in range(3):
            p=b.play(key,(table,list(zip(np.split(a,2),np.split(v,2)))))
            log=json.loads((p/'log.json').read_text())
            t,z=np.loadtxt(p/'capture.csv',delimiter=',').T
            print(key,p.name,round(float(t[-1]-z[-1]),3),flush=True)
            if max(t-z)<.14:break
if __name__=='__main__' and sys.argv[1]=='--dual-26':run()

