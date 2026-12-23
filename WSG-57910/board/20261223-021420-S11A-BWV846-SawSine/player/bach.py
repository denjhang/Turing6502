"""S11A only. Hardware saw 15 then sine 15 until release. No PCM output."""
import csv,time,sys,ctypes
from pathlib import Path
import host as h,score
from capture import capture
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
            end=max(j+1,round(60*min(e,z)))
            change=j+max(1,min(6,(end-j)//2))
            # Change wave 2 to 0, hold all four volume bits high.
            events.setdefault(j,{})[i]=(k,step,0x2F,True)
            if change<end:
                events.setdefault(change,{})[i]=(k,step,0x0F,False)
            events.setdefault(end,{})[i]=(k,step,0x00,False)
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
    reset()
    levels=[0]*4
    waves=[0]*4
    steps=[0]*4
    tones=[0]*4
    log=[]
    with capture(out/'Bach-S11A.wav') as t0:
        try:
            time.sleep(.42)
            tx(h.start(True),1)
            start=clock()
            for j,(l,s) in enumerate(events):
                target=start+l/60
                cmd=bytearray(h.d(136)+h.SAFE)
                for i,(k,step,lev,attack) in s.items():
                    if attack:
                        for d in range(5):
                            cmd+=h.put(i+4*d,((step>>(d*4)&15)<<4) | (8 if d==4 else 0))
                        steps[i]=step
                        tones[i]=k
                    assert lev in (0x2F,0x0F,0x00)
                    cmd+=h.put(i+20,lev)
                    waves[i],lev=divmod(lev,16)
                    levels[i]=lev
                cmd+=h.start(True)
                wait=target-clock()
                if wait>.001:time.sleep(wait-.0008)
                while clock()<target:pass
                before=clock()
                # Request frame boundary stop and wait for MPSSE pin read to return.
                # D7 stays low and C high impedance until well over a full 42 us frame.
                tx(h.d(8)+b'\x81',1)
                t=clock()+.00012
                while clock()<t:pass
                tx(bytes(cmd),1)
                end=clock()
                log.append([l,round(before-t0,6),round(end-t0,6),round((before-target)*1000,3),round((end-before)*1000,3),sum(1<<i for i,v in s.items() if v[3]),*tones,*levels,*steps,*waves])
                if j%600==0:print('at',l/60,levels,flush=True)
            time.sleep(.28)
            tx(h.stop(True),1)
            got=tx(snap,32)
            print('final RAM',got.hex(),'steps',steps,'observed',[p[0] for p in h.decode(got)],flush=True)
        finally:
            try:
                tx(h.stop(True),1)
                reset()
                print('silent and zero readback verified',flush=True)
            finally:
                with (out/'events.csv').open('w',newline='') as f:
                    a=csv.writer(f);a.writerow(['tick60','start','end','late_ms','update_ms','attacks','n0','n1','n2','n3','v0','v1','v2','v3','k0','k1','k2','k3','w0','w1','w2','w3']);a.writerows(log)
            time.sleep(.4)
if __name__=='__main__':
    h.bench=play
    if '--s11a-location' in sys.argv:
        if (out/'Bach-S11A.wav').exists():raise FileExistsError('Keep earlier recording')
        mm=ctypes.WinDLL('winmm')
        mm.timeBeginPeriod(1)
        try:h.main()
        finally:mm.timeEndPeriod(1)

