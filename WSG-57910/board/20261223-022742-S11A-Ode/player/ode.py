"""S11A only. Measured sine to saw piano decay. No PCM output."""
import csv,time,sys,ctypes
from pathlib import Path
import host as h,score
import burst, gc, json
codes=json.loads((score.root/'envelope.json').read_text())['saw']
assert len(codes)==5
clock=time.perf_counter
def env(freq,gate,i):
    stretch=min(1.20,max(.80,(440/freq)**.22))
    # A4 long note: 2 seconds to silence. Short notes reach their tail before reattack.
    scale=min(stretch,gate/120)
    for t,v in zip([0,8,19,34,54,82,120],[15,*(32+c for c in codes),0]):
        yield round(t*scale),v

def plan():
    events={}
    lanes=score.build()
    for i,q in enumerate(lanes):
        for j,gate,k in q:
            freq=440*2**((k-69)/12)
            step=round(freq*h.M/h.FS)
            for delta,packed in env(freq,gate,i):
                events.setdefault(j+delta,{})[i]=(k,step,packed,delta==0)
    return sorted(events.items())
events=plan()
out=score.root
count=sum(a for _,s in events for _,_,_,a in s.values())
assert count==sum(map(len,score.build()))
print('Ode to Joy',count,'attacks',len(events),'event groups',flush=True)
def play(tx,*args):
    snap=b''.join(h.get(i) for i in range(32))
    def reset():
        tx(h.SAFE+b''.join(h.put(i,0) for i in range(32)))
        assert tx(snap,32)==bytes(32)
        try:tx(h.start(False),1);time.sleep(.005)
        finally:tx(h.stop(False),1)
        assert tx(snap,32)==bytes(32)
    levels=[0]*4
    waves=[0]*4
    steps=[0]*4
    tones=[0]*4
    log=[]
    schedule=[]
    for l,s in events:
        cmd=bytearray(burst.begin())
        for i,(k,step,packed,attack) in s.items():
            if attack:
                for d in range(5):
                    cmd+=burst.put(i+4*d,((step>>(d*4)&15)<<4))
                steps[i]=step
                tones[i]=k
            assert packed in (0x0f,*[32+c for c in codes],0)
            cmd+=burst.put(i+20,packed)
            waves[i],levels[i]=divmod(packed,16)
        cmd+=burst.finish()
        schedule.append((l,bytes(cmd),[sum(1<<i for i,v in s.items() if v[3]),*tones,*levels,*steps,*waves]))
    print('prepacked groups',len(schedule),'max bytes',max(len(m) for _,m,_ in schedule),flush=True)
    reset()
    gc.collect()
    gc.disable()
    try:
        tx(h.start(True),1)
        start=clock()
        for l,cmd,state in schedule:
            target=start+l/60
            wait=target-clock()
            if wait>.0015:time.sleep(wait-.0013)
            while clock()<target:pass
            before=clock()
            tx(cmd)
            end=clock()
            log.append([l,round(before-start,6),round(end-start,6),round((before-target)*1000,3),round((end-before)*1000,3),*state])
        time.sleep(.28)
        tx(h.stop(True),1)
        got=tx(snap,32)
        again=tx(snap,32)
        print('second read',again.hex(),'same',again==got,'guard zero',got[24:]==again[24:]==bytes(8),flush=True)
        print('final RAM',got.hex(),'steps',steps,'observed',[p[0] for p in h.decode(got)],flush=True)
    finally:
        gc.enable()
        try:
            tx(h.stop(True),1)
            reset()
            print('silent and zero readback verified',flush=True)
        finally:
            with (out/'events.csv').open('w',newline='') as f:
                a=csv.writer(f);a.writerow(['tick60','start','end','late_ms','update_ms','attacks','n0','n1','n2','n3','v0','v1','v2','v3','k0','k1','k2','k3','w0','w1','w2','w3']);a.writerows(log)
if __name__=='__main__':
    h.bench=play
    if '--s11a-location' in sys.argv:
        if (out/'events.csv').exists():
            out=out/time.strftime('repeat-%Y%m%d-%H%M%S')
            out.mkdir()
        mm=ctypes.WinDLL('winmm')
        mm.timeBeginPeriod(1)
        try:h.main()
        finally:mm.timeEndPeriod(1)


