import host as h, engine,timed as t,ode
def test(tx,*_):
    t.check_rom()
    tail=[(j-5530,{i:(k,step,packed&240,attack) for i,(k,step,packed,attack) in g.items()}) for j,g in ode.events if j>5530]
    wanted=[25866,16295,9689,3233]
    print('last',tail[-1][0]/60,'s',len(tail),'groups')
    normal=t.begin
    def fixed():
        return t.d(8)*60+t.d(136)+t.d(128)
    try:
        for idx in range(8):
            t.begin=normal if idx%2==0 else fixed
            t.reset(tx)
            seq=engine.schedule(tail)
            duration,_=engine.stream(tx,seq)
            tx(h.stop(True),1)
            b=tx(t.snap,32)
            k=[x[0] for x in h.decode(b)]
            print(idx,t.begin.__name__,round(duration,5),k,k==wanted,b==tx(t.snap,32),b[20:].hex(),flush=True)
    finally:
        t.reset(tx)
        print('silence verified')
h.bench=test
h.main()
