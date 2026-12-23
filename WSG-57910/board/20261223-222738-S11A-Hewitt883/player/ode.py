"""Play only the selected existing Hewitt BWV 883 MIDI, via the physical S11A."""
from pathlib import Path
import hashlib,math,os
import score,host as h
root=score.root
src=Path((root/'source.txt').read_text(encoding='utf8').strip())
assert hashlib.sha256(src.read_bytes()).hexdigest()==(root/'source.sha256').read_text()
notes=score.read()
assert len(notes)==1539
reference=os.getenv('S11A_REFERENCE')=='yes'
if reference:notes=[n for n in notes if n[0]<10.5]
events_by_tick={}
lanes=[[] for i in range(4)]
shortened=0
for a,e,key,vel in notes:
    j=round(a*60)
    def cost(i):
        if not lanes[i]:return -1
        t,b,k,v=lanes[i][-1]
        if t==j:return 1e6
        return max(0,b-j)*.4+max(0,6-(j-t))*5+abs(key-k)*.003+max(0,min(8,b+8-j))*.03
    i=min(range(4),key=cost)
    if lanes[i] and lanes[i][-1][1]>j:shortened+=1
    lanes[i].append((j,max(j+1,round(e*60)),key,vel))
for i,q in enumerate(lanes):
    for ix,(j,b,k,v) in enumerate(q):
        freq=440*2**((k-69)/12)
        step=round(h.M*freq/h.FS)
        assert 0<step<h.M
        stop=q[ix+1][0] if ix+1<len(q) else b+20
        tau=min(.97,max(.40,.70*(261.63/freq)**.34*(v/65)**.16))
        # The descending saw and sine fundamentals differ by only five degrees.
        # Modulate the bright transient with touch and pitch. High notes soften sooner.
        bright=max(2,min(7,round(3.6+.065*(v-56)+.09*(60-k))))
        last=None
        for t in range(j,min(stop,b+13)):
            dt=(t-j)/60
            body=.39*math.exp(-dt/.089)+.61*math.exp(-dt/tau)
            released=math.exp(-max(0,t-b)/2.85)
            w=2 if reference else (3 if t-j<bright else 0)
            # Reduce the level at handover to offset the larger sine fundamental.
            amp=15 if t==j else (0 if t>=b+12 else round(15*body*released*(1 if w else .67)))
            if t!=j and t%3 and t!=b+12 and (reference or t-j!=bright):continue
            p=w*16+amp if amp else 0
            if p!=last:
                events_by_tick.setdefault(t,{})[i]=(k,step,p,t==j)
                last=p
            if last==0:break
events=sorted(events_by_tick.items())
levels=[0]*4
count=0
for tick,g in events:
    for i,(k,step,p,attack) in g.items():
        assert not p or (p>>4 in ((2,) if reference else (3,0)))
        if attack:
            assert p==(47 if reference else 63)
            count+=1
        else:assert (p&15)<=levels[i]
        levels[i]=p&15
assert count==len(notes) and not any(levels)
print('Hewitt883',count,'attacks',len(events),'groups',events[-1][0]/60,'seconds',shortened,'gates shortened',flush=True)
