import host as h, time, statistics
def probe(tx,*args):
    for n in [1,512,1024,4096,16384,32768]:
        b=bytes([128,128,255])*n+b'\x81'
        u=[]
        for j in range(12):
            t=time.perf_counter()
            assert tx(b,1)==b'\x80'
            u.append(round((time.perf_counter()-t)*1e6))
        print(n,min(u),statistics.median(u),max(u))
h.bench=probe
h.main()
