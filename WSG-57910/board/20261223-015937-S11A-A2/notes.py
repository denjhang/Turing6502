import host as h, time, csv
def test(tx,*_):
    snap=b''.join(h.get(i) for i in range(32))
    def load(data):
        tx(b''.join(h.put(i,data[i]) for i in [20,21,22,23,*range(20),*range(24,32)]))
        assert tx(snap,32)==data
    def run(wb,t):
        try:
            tx(h.start(wb),1)
            a=time.perf_counter()
            time.sleep(t)
        finally:
            b=time.perf_counter()
            tx(h.stop(wb),1)
        return b-a
    with open('notes.csv','w',newline='') as f:
        out=csv.writer(f);out.writerow(['cycle','dt','frames','seed','actual','expected','ok','reread'])
        try:
            seed=h.encode(h.chord(0))
            load(seed)
            for i in range(96):
                dt=run(True,.003+i%8*.0004)
                got=tx(snap,32)
                ps=h.decode(seed)
                n=((h.decode(got)[1][1]-ps[1][1])*pow(ps[1][0],-1,h.M))%h.M
                want=h.encode([(k,(p+n*k)%h.M,w,v) for k,p,w,v in ps])
                ok=want==got and int(dt*h.FS)-10<n<int(dt*h.FS)+520
                again=tx(snap,32) if not ok else b''
                out.writerow([i,dt,n,seed.hex(),got.hex(),want.hex(),ok,again.hex()]);f.flush()
                if not ok:
                    print('fail',i,n,seed.hex(),got.hex(),again==got)
                    break
                seed=got
            else:print('96 consecutive musical starts and stops without reload passed')
        finally:
            load(bytes(32));run(False,.004);assert tx(snap,32)==bytes(32);print('32 zeros verified')
h.bench=test
h.main()
