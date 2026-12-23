import csv,json,statistics
import ode,score
root=score.root
rows=list(csv.DictReader((root/'events.csv').open()))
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
times=sorted(float(line['update_ms']) for line in rows)
o=dict(last_s=float(rows[-1]['end']),notes=notes,maxpoly=maxpoly,groups=len(rows),median_ms=statistics.median(times),p95_ms=times[int(len(times)*.95)],max_ms=max(times),over_16_67ms=sum(t>1000/60 for t in times))
print(o)
(root/'audit.json').write_text(json.dumps(o,indent=2))
