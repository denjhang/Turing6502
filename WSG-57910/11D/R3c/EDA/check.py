"""Compare reopened Standard exports with the independent R3c pin manifest."""
from pathlib import Path
import json, re, sys
from collections import defaultdict
ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent.parent/'R2'))
import verify as r2
r2.HERE=ROOT
def read(p):
    return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))

if not __debug__:
    raise RuntimeError('assertions required')
project=read('project.json')
assert project['title']=='WSG 018 S11D R3c 6CH 4MHz'
spec=read('../pins.json')
actual={}
assert len(project['schematics'])==2
for i,p in enumerate(project['schematics'],1):
    folder=f'{i:02}'
    src=read(folder+'/sheet.json')
    assert src==p['dataStr']
    assert src['head']['uuid']==['5eaa45833ff14e978554177a9d581f1c','d3c3c4668a484f19a6c8b5d6928b3629'][i-1]
    assert p['title']==['01 S11D R3c 6CH','02 S11D R3c 4066'][i-1]
    frame=src['shape'][0]
    assert '~'+p['title']+'~' in frame and f'~{i}/2~' in frame and '~R3c~' in frame
    pins=r2.check(folder)
    assert not set(actual)&set(pins)
    actual.update(pins)
    def geometry(s):
        libs={}
        for raw in s['shape'][1:]:
            if not raw.startswith('LIB~'):continue
            lib,*items=raw.split('#@$')
            ref=next(t.split('~')[12] for t in items if t.startswith('T~P~'))
            assert ref not in libs
            x,y=map(float,lib.split('~')[1:3])
            libs[ref]=(lib.split('~')[3:6]+lib.split('~')[7:9],[(t.split('^^')[4].split('~')[4],t.split('^^')[3].split('~')[4],float(t.split('~')[4])-x,float(t.split('~')[5])-y) for t in items if t.startswith('P~')])
        return libs
    new=geometry(src)
    old=geometry(read('../../R3/'+folder+'/sheet.json'))
    assert new.keys()==old.keys(), new.keys() ^ old.keys()
    assert new==old,[(k,new[k][0],old[k][0]) for k in new if new[k]!=old[k]]
assert actual==spec,[(p,n,actual.get(p)) for p,n in spec.items() if actual.get(p)!=n]
nets=defaultdict(list)
for p,n in actual.items():
    if n!='NC':nets[n].append(p)
assert min(map(len,nets.values()))>=2
nets={n:sorted(ps) for n,ps in sorted(nets.items())}
(ROOT/'derived.net').write_text(''.join('(\n'+n+'\n'+'\n'.join(pp)+'\n)\n' for n,pp in nets.items()),encoding='ascii')
print('Merged pins',len(actual),'nets',len(nets),'matched, original component geometries OK')
native=ROOT/'native.net'
if native.exists():
    entries=[s.split() for s in re.findall(r'\(\n([^)]+)\)',native.read_text(encoding='utf-8-sig'))]
    assert {n:sorted(pp) for n,*pp in entries}==nets
    print('Native Protel nets matched')
