"""D4 stays LOW across the write/read between the two edges. A and B alternate."""
from hold import *
def edge(code,high,next_high):
    before=16 if high else 0
    after=16 if next_high else 0
    return (d(224+before)*2+bytes([0x82,code,255])+d(96+before)*3+
            d(64+before)*8+d(96+before)*3+d(224+before)*2+INPUT+
            d(224+before)*2+d(96+before)*2+d(32+before)*8+b'\x83'+
            d(32+after)*8+b'\x83'+d(96+after)*2+d(224+after)*2)
def trial(dev,ka,kb,order):
    a=stim(3200,1,ka,kb)
    p=OUT/('edge-'+str(time.time_ns()))
    log=[]
    cmds={}
    for m in set(order):
        def part(j,v):
            if m=='-':return edge(v,True,True)
            up='AB'[j%2]==m
            return edge(v,not up,up)
        cmds[m]=b''.join(part(j,v)+bytes([143,13,0]) for j,v in enumerate(a))
    with capture(p.with_suffix('.wav')) as start:
        time.sleep(.24)
        for i,m in enumerate(order):
            assert send(dev,frame(128),2)==bytes([128,128])
            time.sleep(.075)
            if m=='A':assert send(dev,edge(128,True,False),2)==bytes([128,128])
            t=time.perf_counter()
            r=send(dev,cmds[m],len(a)*2)
            u=time.perf_counter()
            if m=='A':assert send(dev,edge(128,False,True),2)==bytes([128,128])
            log.append(dict(mode=m,t=t-start,u=u-start))
            p.with_suffix('.'+str(i)+'.bin').write_bytes(r)
            if r[::2]!=a or r[1::2]!=a:raise IOError('SRAM mismatch')
        assert send(dev,frame(128),2)==bytes([128,128])
        time.sleep(.2)
    p.with_suffix('.json').write_text(json.dumps(dict(span=1,ka=ka,kb=kb,log=log)))
    return analyze(p)
if __name__=='__main__' and sys.argv[1:]==['--374-26']:
    with board() as dev:
        dev.setTimeouts(4000,4000)
        for ka,kb,order in [(16,10,'-AB-BA'),(10,16,'-BA-AB')]:
            status=trial(dev,ka,kb,order)
            if status=='short':status=trial(dev,ka,kb,order)
            if status!='pass':break
