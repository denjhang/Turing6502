"""S11A. Existing Ode to Joy performance, introduction and first 8 bars."""
import play, ode, host, time
from capture import capture
end=12+(8+8*4)*40
ode.events=[(tick,g) for tick,g in ode.events if tick<end]
last={}
for _,g in ode.events:last.update(g)
ode.events.append((end,{i:(p[0],p[1],0,False) for i,p in last.items()}))
def test(tx,*args):
    with capture(play.root/'Ode-LMV358.wav') as pos:
        play.program(tx,*args)
        time.sleep(.25)
if __name__=='__main__':
    host.bench=test
    host.main()
