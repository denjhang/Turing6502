"""S11A only. Measured sine to saw piano decay. No PCM output."""
import json

import host as h,score

codes=json.loads((score.root/'envelope.json').read_text())['saw']
assert len(codes)==5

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
if __name__=='__main__':
    import play
    h.bench=play.program
    h.main()
