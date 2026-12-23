"""S11A Ode to Joy. FT232H paces the performance. No PC audio or polling in song."""
import sys,csv,time,json
from pathlib import Path
import engine,timed as t,host as h,ode
root=Path(__file__).resolve().parents[1]
def program(tx,*_):
    t.check_rom()
    seq=engine.schedule(ode.events)
    end_steps=[0]*4
    out=root
    if (out/'blocks.csv').exists():
        out=root/time.strftime('repeat-%Y%m%d-%H%M%S')
        out.mkdir()
    with (out/'commands.csv').open('w',newline='') as f:
        a=csv.writer(f)
        a.writerow(['tick60','voice','midi','step','packed','attack'])
        for tick,g in ode.events:
            for i,(k,step,packed,attack) in g.items():
                a.writerow([tick,i,k,step,packed,int(attack)])
                end_steps[i]=step
    print('prepacked',len(seq),'groups',len(list(engine.blocks(seq))),'writes',sum(len(b) for _,b in seq),'bytes',seq[-1][0]/60,'s',flush=True)
    t.reset(tx)
    try:
        duration,log=engine.stream(tx,seq)
        tx(h.stop(True),1)
        got=tx(t.snap,32)
        again=tx(t.snap,32)
        result=dict(plan_s=seq[-1][0]/60,wall_s=duration,delta_ms=(duration-seq[-1][0]/60)*1000,
            first_read=got.hex(),second_read=again.hex(),same=again==got,zero_volume_and_guard=got[20:]==bytes(12),
            steps=end_steps,observed=[row[0] for row in h.decode(got)])
        print(result,flush=True)
        (out/'result.json').write_text(json.dumps(result,indent=2))
        with (out/'blocks.csv').open('w',newline='') as f:
            a=csv.writer(f);a.writerow(['first_tick','last_tick','bytes','call_start_s','call_end_s']);a.writerows(log)
    finally:
        t.reset(tx)
        print('silence verified',flush=True)
if __name__=='__main__':
    h.bench=program
    h.main()
