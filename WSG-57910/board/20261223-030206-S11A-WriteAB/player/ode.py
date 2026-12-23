"""S11A only. Measured sine to saw piano decay. No PCM output."""
import json

import host as h,score

codes=json.loads((score.root/'envelope.json').read_text())['saw']
assert len(codes)==5

# The notes start on the original grid. Snap the four envelope tails to a
# common quarter-beat grid. Keep all distinct attacks, including the rolled ending.
def plan():
    events={}
    lanes=score.build()
    for i,q in enumerate(lanes):
        for idx,(j,gate,k) in enumerate(q):
            f=440*2**((k-69)/12)
            step=round(f*h.M/h.FS)
            nxt=q[idx+1][0] if idx+1<len(q) else 999999
            end=min(nxt,j+gate+10,j+round(120*min(1.20,max(.80,(440/f)**.22))))
            events.setdefault(j,{})[i]=(k,step,15,True)
            # No forced hard cut between touching notes; keep the previous
            # phase advancing through the tail until the next attack.
            changes=[(10,5),(30,3),(50,2),(80,1)]
            for dt,c in changes:
                target=12+10*round((j+dt-12)/10)
                if j<target<end-3:
                    events.setdefault(target,{})[i]=(k,step,32+c,False)
            if end<nxt:
                target=min(nxt,12+10*round((end-12)/10))
                if target<nxt:events.setdefault(target,{})[i]=(k,step,0,False)
    return sorted(events.items())
events=plan()
out=score.root
count=sum(a for _,s in events for _,_,_,a in s.values())
assert count==sum(map(len,score.build()))
print('Ode to Joy',count,'attacks',len(events),'event groups',flush=True)
if __name__=='__main__':
    import play
    h.bench=play.program
    h.main()
