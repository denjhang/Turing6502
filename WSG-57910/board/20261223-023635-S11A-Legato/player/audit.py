from pathlib import Path
import csv,collections,json
import engine,ode,timed as t
p=Path(__file__).resolve().parents[1]
old=p.parent/'20261223-023125-S11A-Ode-Clock'
def parse(d):
    with (d/'commands.csv').open() as f:
        return [list(map(int,r)) for r in list(csv.reader(f))[1:]]
a,b=parse(old),parse(p)
attacks=lambda r:[e for e in r if e[-1]]
assert sorted(attacks(a))==sorted(attacks(b))
assert len(attacks(a))==352
last=[0]*4
for tick,i,k,step,packed,attack in b:
    v=packed&15
    if attack:assert packed==15
    else:assert v<last[i] and (packed>>4==2 or v==0)
    last[i]=v
assert last==[0]*4
seq=engine.schedule(ode.events)
assert b''.join(b for _,b in seq)==b''.join(b for _,_,b in engine.blocks(seq))
for (tick,m),(l,g) in zip(seq,ode.events):
    assert tick==l and m[0]==143
    assert m[3:].startswith(t.begin()) and m.endswith(t.finish())
    msg=m[3+len(t.begin()):-len(t.finish())]
    want=[]
    for i,(_,step,packed,attack) in g.items():
        if attack:want.extend((i+4*j,(step>>(4*j)&15)<<4) for j in range(5))
        want.append((20+i,packed))
    got=[]
    for j in range(0,len(msg),12):
        r=msg[j:j+12]
        assert r[1]&152==144 and r==t.d(r[1])+t.c(r[4])+t.d(r[1]-128)+t.d(r[1])
        got.append(((r[1]&7)|((r[1]>>2)&24),r[4]))
    assert got==want
o=dict(same_attacks=len(attacks(a)),before=len(set(e[0] for e in a)),after=len(seq),packets=sum(len(m) for _,m in seq),peak_packet=max(len(m) for _,m in seq))
print(o)
(p/'audit.json').write_text(json.dumps(o,indent=2))
