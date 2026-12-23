import host as h,burst as b,time,random,statistics
def check(tx,*args):
    snap=b''.join(h.get(i) for i in range(32))
    rng=random.Random(746)
    def reset():
        tx(h.SAFE+b''.join(h.put(j,0) for j in range(32)))
        tx(h.start(False),1)
        time.sleep(.005)
        tx(h.stop(False),1)
        assert tx(snap,32)==bytes(32)
    reset()
    try:
        times=[]
        seed=h.encode([(1,0,2,0),(500,0,2,0),(600,0,2,0),(700,0,2,0)])
        tx(b''.join(h.put(j,v) for j,v in enumerate(seed)))
        tx(h.start(True),1)
        time.sleep(.01)
        failed=0
        for n in range(64):
            i=n%4
            k=rng.randrange(1000,40000)
            updates={i+j*4:((k>>(4*j))&15)*16 for j in range(5)}
            updates[i+20]=32 if n%8<4 else 0
            msg=b.begin()+b''.join(b.put(j,v) for j,v in updates.items())+b.finish()
            t=time.perf_counter()
            tx(msg+b'\x81',1)
            times.append(round((time.perf_counter()-t)*1e6))
            time.sleep(.002)
            tx(h.stop(True),1)
            got=tx(snap,32)
            params=h.decode(got)
            if params[i][0]!=k or got[i+20]!=updates[i+20] or got[24:]!=seed[24:]:
                failed+=1
                print(n,params[i],k)
            tx(h.start(True),1)
        print('muted checks',64-failed,'of 64; command bytes',len(msg),'incl USB ack us',min(times),statistics.median(times),max(times))
        assert failed==0
    finally:
        tx(h.stop(True),1)
        reset()
h.bench=check
h.main()
