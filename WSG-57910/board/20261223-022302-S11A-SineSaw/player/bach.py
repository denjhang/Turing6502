"""S11A only. Measured sine to saw piano decay. No PCM output."""
import csv,time,sys,ctypes
from pathlib import Path
import host as h,score
import burst, gc, json
codes=json.loads((score.root/'envelope.json').read_text())['saw']
assert len(codes)==5
def env(freq,gate):
    stretch=min(1.25,max(.75,(440/freq)**.22))
    tail=[min(max(1,round(t*stretch)),max(1,gate)+i) for i,t in enumerate([4,8,14,22,34,50])]
    return [(0,0x0F),*zip(tail,[*(32+c for c in codes),0])]

clock=time.perf_counter

def plan():
    lanes=[[] for _ in range(4)]
    for a,e,k,v in sorted((a-40/768 if k==55 and round(a*768)==72556 else a,e,k,v) for a,e,k,v in score.read()):
        def cost(q):
            if not q:return -1
            t,b,n,_,z=q[-1]
            return max(0,b-a)*2+max(0,.088-(a-t))*100+abs(k-n)*.003+min(.13,max(0,z-a))
        lane=min(lanes,key=cost)
        if lane:lane[-1][4]=min(a,lane[-1][4])
        lane.append([a,e,k,v,e+.14])
    events={}
    for i,q in enumerate(lanes):
        for a,e,k,v,z in q:
            freq=440*2**((k-69)/12)
            step=round(freq*h.M/h.FS)
            j=round(a*60)
            for delta,packed in env(freq,round(e*60)-j):
                if delta and j+delta>=round(60*z):break
                events.setdefault(j+delta,{})[i]=(k,step,packed,delta==0)
            events.setdefault(max(j+1,round(60*z)),{}).setdefault(i,(k,step,0,False))
    # Do not stop the hardware for redundant off events.
    last=[0]*4
    for t,g in sorted(events.items()):
        for i,(_,_,v,attack) in list(g.items()):
            if not attack and v==last[i]: del g[i]
            last[i]=v
        if not g:del events[t]
    assert last==[0]*4
    return sorted(events.items())
events=plan()
out=score.root
count=sum(a for _,s in events for _,_,_,a in s.values())
assert count==740,count
print('BWV846 fugue',count,'attacks',len(events),'event groups',flush=True)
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
                    cmd+=burst.put(i+4*d,((step>>(d*4)&15)<<4)|(8 if d==4 else 0))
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
        if (out/'events.csv').exists():raise FileExistsError('Keep earlier run')
        mm=ctypes.WinDLL('winmm')
        mm.timeBeginPeriod(1)
        try:h.main()
        finally:mm.timeEndPeriod(1)


