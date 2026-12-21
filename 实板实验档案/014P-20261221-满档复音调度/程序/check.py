from pathlib import Path
import csv, numpy as np, json
import time_share as ts
import compare
root=ts.f.root
assert list(ts.f.b.ROM[64:96])==[124+i//4 for i in range(32)]
for row in csv.DictReader((root/'results.csv').open()):
    path=root/'记录'/row['batch']
    mode=row['key']
    g=np.fromfile(path/'gain.bin','u1')
    if mode in ('S1','T1','R1','S2','T2','R2'):
        import banks
        data=banks.plan(mode,*map(int,(path/'range.txt').read_text().split()))
        for name,ref in zip(('phase','gain','voice'),data):
            assert np.array_equal(np.fromfile(path/(name+'.bin'),'u1'),ref)
        print(mode,row['batch'],'match',int(g.min()),int(g.max()),'max gain jump',abs(np.diff(g.astype(int))).max())
        continue
    assert np.all(g==255)
    p=np.fromfile(path/'phase.bin','u1')
    assert np.all((p>=64)&(p<96))
    if mode in ('equal','weighted'):
        assert np.array_equal(p,ts.f.pair(mode))
        print(mode,row['batch'],compare.peaks(compare.audio(path)))
    if mode not in ('time','duet','bach'):continue
    st,sec=(85,16) if mode=='bach' else (91,4)
    owner=np.empty_like(p)
    ph,env=ts.schedule(st,sec)
    assert np.array_equal(p,ts.route(ph,env,2 if mode=='duet' else 1,owner))
    if (path/'voice.bin').exists():
        assert np.array_equal(np.fromfile(path/'voice.bin','u1'),owner)
    else:owner.tofile(path/'owner-reconstructed.bin')
    note=owner!=255
    assert (env[owner[note],np.flatnonzero(note)]>0).all()
    assert np.array_equal(ph[owner[note],np.flatnonzero(note)],p[note])
    info=dict(mode=mode,start=st,duration=sec,slots=len(g),gain=[int(g.min()),int(g.max())],allocation=[int(sum1) for sum1 in [(owner==j).sum() for j in [0,1,2,3,255]]],maxVoices=int(np.max((env>0).sum(0))),phaseMatch=True)
    (path/'schedule-audit.json').write_text(json.dumps(info,indent=1))
    print(info)

