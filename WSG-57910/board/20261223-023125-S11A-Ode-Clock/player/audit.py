import csv,json,statistics
import ode,score
root=score.root
rows=list(csv.DictReader((root.parent/'20261223-022742-S11A-Ode'/'events.csv').open()))
assert len(rows)==len(ode.events)
states=[[0]*4 for _ in range(4)]
notes=[0]*4
maxpoly=0
for line,(tick,g) in zip(rows,ode.events):
    assert int(line['tick60'])==tick
    for i,(n,k,packed,attack) in g.items():
        w,v=divmod(packed,16)
        if attack:
            assert (w,v)==(0,15)
            notes[i]+=1
        else:
            assert n==states[i][0] and k==states[i][1] and v<states[i][3]
        states[i]=[n,k,w,v]
    assert int(line['attacks'])==sum(1<<i for i,x in g.items() if x[3])
    for i,st in enumerate(states):
        assert st==[int(line[f'{name}{i}']) for name in 'nkwv']
    maxpoly=max(maxpoly,sum(st[3]>0 for st in states))
assert notes==list(map(len,score.build())) and maxpoly==4
assert all(st[3]==0 for st in states)

import engine,timed as t
t.check_rom()
seq=engine.schedule(ode.events)
chunks=list(engine.blocks(seq))
assert b''.join(c[2] for c in chunks)==b''.join(b for _,b in seq)
ticks=0
maxerr=0
for (l,msg),(tick,group) in zip(seq,ode.events):
    assert tick==l and len(msg)%3==0
    data=msg[3:]
    assert msg[0]==143 and data.startswith(t.begin()) and data.endswith(t.finish())
    ticks+=1+int.from_bytes(msg[1:3],'little')+1
    ticks+=(len(msg)//3-2)*.59e-6/engine.unit
    maxerr=max(maxerr,abs(ticks*engine.unit-tick/60)*1000)
    writes=[]
    for i,(_,step,packed,attack) in group.items():
        if attack:
            writes.extend((i+4*j,((step>>(4*j))&15)<<4) for j in range(5))
        writes.append((i+20,packed))
    actual=[]
    cmds=data[len(t.begin()):-len(t.finish())]
    for j in range(0,len(cmds),24):
        chunk=cmds[j:j+24]
        a=chunk[1]
        assert a&152==144
        assert chunk==t.d(a)+t.c(chunk[7])+t.d(a-128)+t.d(a)
        actual.append(((a&7)|((a>>2)&24),chunk[7]))
    assert actual==writes
assert maxerr<.04
o=dict(notes=notes,maxpoly=maxpoly,groups=len(rows),blocks=len(chunks),max_scheduling_roundoff_ms=maxerr,match_previous=True)
print(o)
(root/'audit.json').write_text(json.dumps(o,indent=2))
