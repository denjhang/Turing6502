import host as h,csv,time,random
bad=bytes.fromhex(list(csv.DictReader(open('extended.csv')))[-1]['seed'])
chord=h.encode(h.chord(0))
def test(tx,*_):
    snap=b''.join(h.get(i) for i in range(32))
    def load(data):
        tx(b''.join(h.put(i,data[i]) for i in [20,21,22,23,*range(20),*range(24,32)]))
        if tx(snap,32)!=data:raise IOError('load')
    def run(wb,delay):
        t=time.perf_counter()
        try:
            tx(h.start(wb),1)
            a=time.perf_counter()
            time.sleep(delay)
        finally:
            b=time.perf_counter()
            tx(h.stop(wb),1)
        return b-a,time.perf_counter()-t
    rng=random.Random(23015937)
    with open('follow.csv','w',newline='') as f:
        out=csv.writer(f);out.writerow(['group','i','WB','dt','total','frames','seed','got','want','match','reread'])
        try:
            for group,seed,reps in [('repeat',bad,48),('music',chord,48),('random',None,48),('hold',chord,1)]:
                count=0
                for i in range(reps):
                    start=seed or h.encode([(rng.randrange(1,2**20),rng.randrange(2**20),rng.randrange(8),0) for _ in range(4)])
                    load(start)
                    wb=group=='hold' or i%6!=0
                    dt,total=run(wb,5 if group=='hold' else .00345 if group=='repeat' else rng.uniform(.001,.009))
                    got=tx(snap,32)
                    r=h.decode(start)
                    def expected(n):return h.encode([(k,(p+k*n)%h.M,w,v) for k,p,w,v in r])
                    def score(n):return sum(a==b for a,b in zip(got,expected(n)))
                    n=max(range(max(0,int(dt*h.FS)-12),int(total*h.FS)+13),key=score) if wb else 0
                    want=expected(n)
                    ok=got==want
                    again=tx(snap,32) if not ok else b''
                    out.writerow([group,i,int(wb),dt,total,n,start.hex(),got.hex(),want.hex(),ok,again.hex()]);f.flush()
                    if not ok:
                        print('error',group,i,n,got.hex(),want.hex(),again==got)
                        if got[20:]!=start[20:] or not wb:raise IOError('guard or disabled write changed')
                    count+=ok
                    if i+1-count>=3: break
                print(group,count,'of',i+1,'last n',n,flush=True)
        finally:
            load(bytes(32));run(False,.004);assert tx(snap,32)==bytes(32)
            print('zero readback OK',flush=True)
h.bench=test
h.main()
