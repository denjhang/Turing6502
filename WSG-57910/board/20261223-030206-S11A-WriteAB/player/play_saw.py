"""S11A hardware, Ode to Joy. All saws, original envelopes and event times."""
from pathlib import Path
import time,sys,csv,json
import host as h,engine,timed as t,ode
from phrase import section
root=Path(__file__).resolve().parents[1]
def convert(events):
    return [(tick,{i:(k,step,(32+(p&15)) if p&15 else 0,a)
             for i,(k,step,p,a) in g.items()}) for tick,g in events]
def validate():
    t.check_rom()
    source=ode.events
    new=convert(source)
    assert convert(section('original'))==section('saw')
    x=engine.schedule(source)
    y=engine.schedule(new)
    assert len(x)==len(y)==516
    count=0
    for (j,a),(l,b) in zip(x,y):
        assert j==l and len(a)==len(b)
        for i,(u,v) in enumerate(zip(a,b)):
            if u!=v:
                assert a[i-1]==130 and u==15 and v==47 and a[i+1]==255
                count+=1
    assert count==352
    print(count,'saw attacks, all other command bytes identical')
    return y
def play(tx,*_):
    seq=validate()
    out=root/time.strftime('saw-%Y%m%d-%H%M%S')
    out.mkdir()
    steps=[0]*4
    with (out/'commands.csv').open('w',newline='') as f:
        a=csv.writer(f);a.writerow(['tick60','voice','midi','step','packed','attack'])
        for tick,g in convert(ode.events):
            for i,(k,step,v,attack) in g.items():
                a.writerow([tick,i,k,step,v,int(attack)])
                steps[i]=step
    t.reset(tx)
    try:
        duration,log=engine.stream(tx,seq)
        tx(h.stop(True),1)
        got=tx(t.snap,32)
        again=tx(t.snap,32)
        r=dict(duration=duration,steps=steps,observed=[p[0] for p in h.decode(got)],read1=got.hex(),read2=again.hex(),same=got==again,vol_guard_zero=got[20:]==bytes(12))
        print(r,flush=True)
        (out/'result.json').write_text(json.dumps(r,indent=2))
        with (out/'blocks.csv').open('w',newline='') as f:
            a=csv.writer(f);a.writerow(['first_tick','last_tick','bytes','call_start_s','call_end_s']);a.writerows(log)
    finally:
        t.reset(tx)
        print('silence verified',flush=True)
if __name__=='__main__':
    if '--s11a-location' in sys.argv:
        h.bench=play
        h.main()
    else:validate()
