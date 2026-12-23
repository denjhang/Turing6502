from digital import *
from capture import capture
def bench(tx,*args):
    t.check_rom()
    t.reset(tx)
    try:
        for ix,types in enumerate([['steady','clock','hold','same','long','dwell'],['same','volume','wave','both','sine','saw'],['saw','sine','both','wave','volume','same'],['dwell','long','same','hold','clock','steady']]):
            path=root/f'take{ix}'
            assert not path.with_suffix('.wav').exists()
            with capture(path.with_suffix('.wav')) as pos, path.with_suffix('.log').open('w',newline='') as f:
                time.sleep(.28)
                a=csv.writer(f)
                for tag in types:
                    lane=0
                    k=round(440*h.M/h.FS)
                    w,v=(0,15) if tag=='sine' else (2,5)
                    seed=h.encode([(k,0,w,v),(1,0,2,0),(1,0,2,0),(25001,0,2,0)])
                    init(tx,seed)
                    msg=b''.join(t.wait(2489)+action(tag if tag not in ('sine','saw','steady') else 'clock',j,lane,v) for j in range(6))
                    tx(t.setup+t.finish()+b'\x81',1)
                    start=pos()
                    if tag=='steady':time.sleep(1)
                    else:assert tx(msg+b'\x81',1)==bytes([24])
                    end=pos()
                    tx(h.stop(True),1)
                    got=tx(t.snap,32)
                    parts=h.decode(got)
                    p0,p1,p2,p3=[x[1] for x in parts]
                    a.writerow([tag,start,end,parts[0][0],p1,p2,(p0-k*p1+524288)%h.M-524288,got.hex()])
                    print(ix,tag,start,end,parts[0][0],p1,p2,flush=True)
                    f.flush()
                    t.reset(tx)
    finally:t.reset(tx)
if __name__=='__main__':
    h.bench=bench
    h.main()
