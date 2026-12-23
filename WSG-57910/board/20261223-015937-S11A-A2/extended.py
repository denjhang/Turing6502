import host as h, time, random, csv
def test(tx,*_):
    rng=random.Random(23015937)
    snap=b''.join(h.get(i) for i in range(32))
    def load(seed):
        tx(b''.join(h.put(i,seed[i]) for i in [20,21,22,23,*range(20),*range(24,32)]))
        got=tx(snap,32)
        if got!=seed: raise IOError('load '+seed.hex()+' '+got.hex())
    def run(wb,t):
        a=time.perf_counter()
        try:
            tx(h.start(wb),1)
            b=time.perf_counter()
            time.sleep(t)
        finally:
            c=time.perf_counter()
            tx(h.stop(wb),1)
        return c-b,time.perf_counter()-a
    with open('extended.csv','w',newline='') as f:
        out=csv.writer(f);out.writerow(['round','WB','sleep_s','outer_s','reference','n','seed','actual','expected','pass'])
        for i in range(129):
            wb=i%4!=0 or i==128
            ref=(i//4+i%4)%4
            ps=[(rng.randrange(h.M),rng.randrange(h.M),rng.randrange(8),0) for j in range(4)]
            ps[ref]=(1 if i==128 else ps[ref][0]|1,ps[ref][1],ps[ref][2],0)
            seed=h.encode(ps);load(seed)
            dt,total=run(wb,5 if i==128 else rng.uniform(.001,.009))
            got=tx(snap,32)
            n=((h.decode(got)[ref][1]-ps[ref][1])*pow(ps[ref][0],-1,h.M))%h.M if wb else 0
            want=h.encode([(k,(p+n*k)%h.M,w,v) for k,p,w,v in ps])
            ok=got==want and (not wb or (0<n<=total*h.FS+6 and dt*h.FS-6<=n))
            out.writerow([i,int(wb),dt,total,ref,n,seed.hex(),got.hex(),want.hex(),ok]);f.flush()
            if not ok: raise IOError((i,n,dt,total,got.hex(),want.hex()))
            if i%32==31 or i==128: print('passed',i+1,dt,total,n)
    load(bytes(32));run(False,.004)
    assert tx(snap,32)==bytes(32)
    print('RAM cleared and checked')
h.bench=test
h.main()
