"""BWV 883 from the user's local MIDI, S11A four-voice saw-only control."""
from pathlib import Path
import hashlib,math,collections
import score,host as h
root=score.root
src=Path((root/'source.txt').read_text(encoding='utf8').strip())
assert hashlib.sha256(src.read_bytes()).hexdigest()==(root/'source.sha256').read_text()
notes=score.read()
assert len(notes)==2359
events_by_tick={}
lanes=[[] for i in range(4)]
shortened=0
for a,e,key,vel in notes:
    j=round(a*60)
    def cost(i):
        if not lanes[i]:return -1
        t,b,k,v=lanes[i][-1]
        return max(0,b-j)*.4+max(0,6-(j-t))*5+abs(key-k)*.003+max(0,min(8,b+8-j))*.03
    while all(q and q[-1][0]>=j for q in lanes):j+=1
    i=min((i for i in range(4) if not lanes[i] or lanes[i][-1][0]<j),key=cost)
    if lanes[i] and lanes[i][-1][1]>j:shortened+=1
    lanes[i].append((j,max(j+1,round(e*60)),key,vel))
for i,q in enumerate(lanes):
    for ix,(j,b,k,v) in enumerate(q):
        freq=440*2**((k-69)/12)
        step=round(h.M*freq/h.FS)
        assert 0<step<h.M
        stop=q[ix+1][0] if ix+1<len(q) else b+20
        tau=min(.88,max(.36,.63*(261.63/freq)**.30*(v/65)**.16))
        last=None
        for t in range(j,min(stop,b+13)):
            dt=(t-j)/60
            gain=(.45*math.exp(-dt/.10)+.55*math.exp(-dt/tau))*math.exp(-max(0,t-b)/2.7)
            amp=15 if t==j else (0 if t>=b+12 else round(15*gain))
            # Group simultaneous decay writes on a shared grid. Attacks keep their own tick.
            if t!=j and t%3 and t!=b+12:continue
            if amp!=last:
                events_by_tick.setdefault(t,{})[i]=(k,step,32+amp if amp else 0,t==j)
                last=amp
            if last==0:break
events=sorted(events_by_tick.items())
levels=[0]*4
count=0
for tick,g in events:
    for i,(k,step,p,attack) in g.items():
        assert not p or p>>4==2
        if attack:
            assert p==47
            count+=1
        else:assert (p&15)<levels[i]
        levels[i]=p&15
assert count==len(notes) and not any(levels)
print('BWV883',count,'attacks',len(events),'groups',events[-1][0]/60,'seconds',shortened,'gates shortened',flush=True)
