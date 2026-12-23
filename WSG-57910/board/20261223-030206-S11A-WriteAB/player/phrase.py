import engine,ode,timed as t,host as h,time,csv
from capture import capture
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def section(mode,first=12+16*4*40,length=320):
    group=[]
    for tick,changes in ode.events:
        if not first<=tick<first+length:continue
        g={}
        for i,(k,step,packed,attack) in changes.items():
            v=packed&15
            if mode=='saw' and v:packed=32+v
            if mode=='flat' and v:packed=32+5
            g[i]=(k,step,packed,attack)
        group.append((tick-first+12,g))
    group.append((length+12,{i:(0,0,0,False) for i in range(4)}))
    return group
def check(tx,*_):
    t.check_rom()
    t.reset(tx)
    try:
        for mode in ['original','saw','flat']:
            seq=engine.schedule(section(mode))
            path=root/f'phrase-{mode}.wav'
            assert not path.exists()
            with capture(path) as pos:
                time.sleep(.24)
                print(mode,len(seq),sum(len(m) for _,m in seq),pos(),flush=True)
                duration,_=engine.stream(tx,seq)
                tx(h.stop(True),1)
                data=tx(t.snap,32)
                print('duration',duration,'pos',pos(),'steps',[p[0] for p in h.decode(data)],'guard',data[20:].hex(),flush=True)
                t.reset(tx)
    finally:t.reset(tx)
if __name__=='__main__':
    h.bench=check
    h.main()
