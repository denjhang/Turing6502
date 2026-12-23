import host as h,timed as t,csv,time,sys,statistics
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def action(kind,j,lane=0,vol=0):
    r=20+lane
    if kind=='clock': return b''
    if kind=='hold': return t.begin()+t.finish()
    if kind=='same': p=t.put(r,32+vol)
    if kind=='volume':p=t.put(r,32+(vol if j%2 else max(0,vol-2)))
    if kind=='wave':p=t.put(r,32+vol if j%2 else vol)
    if kind=='both':p=t.put(r,32+vol if j%2 else (15 if vol else 0))
    if kind=='long':p=t.put(r,32+vol)*18
    if kind=='dwell':p=t.put(r,32+vol)+t.d(128)*180
    if kind=='fixed':return t.d(8)*100+t.d(136)+t.d(128)+t.put(r,32+vol)+t.finish()
    return t.begin()+p+t.finish()
def init(tx,seed):
    tx(h.SAFE+b''.join(h.put(i,v) for i,v in enumerate(seed)))
    assert tx(t.snap,32)==seed
def bench(tx,*args):
    t.check_rom()
    t.reset(tx)
    ks=[19378,1,1,25001]
    seed=h.encode([(k,0,2,0) for k in ks])
    try:
        with (root/'digital.csv').open('x',newline='') as f:
            a=csv.writer(f)
            a.writerow(['rep','kind','time','p1','p2','p0err','p3err','wrongK','wrongV','guard','different','raw'])
            for rep in range(6):
                for kind in ['clock','hold','same','fixed','long','dwell']:
                    init(tx,seed)
                    # 12 changes, common active time. Include one startup and exit in all cases.
                    b=t.setup+t.finish()+b''.join(t.wait(230)+action(kind,j) for j in range(12))+t.wait(230)+t.begin()
                    then=time.perf_counter()
                    assert tx(b+b'\x81',1)==b'\x80'
                    dt=time.perf_counter()-then
                    got=tx(t.snap,32)
                    again=tx(t.snap,32)
                    parts=h.decode(got)
                    p=[q[1] for q in parts]
                    def err(i):return (p[i]-ks[i]*p[1]+h.M//2)%h.M-h.M//2
                    a.writerow([rep,kind,round(dt*1e3,3),p[1],p[2],err(0),err(3),int(ks!=[q[0] for q in parts]),int(seed[20:24]!=got[20:24]),int(seed[24:]!=got[24:]),int(again!=got),got.hex()])
                    f.flush()
    finally:t.reset(tx)
if __name__=='__main__':
    h.bench=bench
    h.main()
