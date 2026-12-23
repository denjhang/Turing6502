"""Replay checks without any USB access."""
from pathlib import Path
import json, wave, csv, contextlib, io
import numpy as np
import runner
root=runner.b.ROOT/'记录'
res=[]
audit=[]
for p in sorted(root.iterdir()):
    if not p.is_dir() or not (p/'restore.txt').exists():continue
    mode=(p/'mode.txt').read_text()
    log=json.loads((p/'log.json').read_text())
    exp=runner.rows(mode)
    assert len(log)==len(exp)
    total=0
    for j,(r,(v,on,a)) in enumerate(zip(log,exp)):
        assert (r['v'],r['selected'],r['n'],r['errors'])==(v,on,len(a),0)
        raw=(p/f'{j}.read').read_bytes()
        assert raw[0]==0 and raw[1::2]==raw[2::2]==a==(p/f'{j}.addr').read_bytes()
        total+=len(raw)
    before,after=(p/'restore.txt').read_text().lower().split(' -> ')
    assert before==after
    with wave.open(str(p/'capture.wav')) as f:
        dur=f.getnframes()/48000
        x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2).astype(float)
    margin=dur-log[-1]['u']
    usable=margin>.10
    audit.append([p.name,mode,total,before,after,dur,round(margin,3),usable,int((abs(x)>=32767).sum())])
    print(audit[-1])
    if not usable:continue
    with contextlib.redirect_stdout(io.StringIO()):runner.analyze(p)
    for j,r in enumerate(json.loads((p/'levels.json').read_text())):
        res.append([p.name,mode,j,r['v'],int(r['selected']),*r['tone'],*r['mid'],r['edge_peak'],r['clip_count'],*r['peakHz']])
def store(name,head,rows):
    with (root/(name+'.csv')).open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(head.split())
        w.writerows(rows)
store('runs','id mode bytes before after seconds end_margin_s usable fullscale',audit)
store('levels','id mode segment code WR L_dBFS R_dBFS L_2_5k R_2_5k edge_peak clips_in_window L_peak_Hz R_peak_Hz',res)
print('bytes',sum(r[2] for r in audit),'steady fullscale',sum(r[10] for r in res))
sc={r[3]:r for r in res if r[1].startswith('scan')}
print('scan codes',len(sc))
if len(sc)==256:
    y=np.array([sc[i][5] for i in range(256)])
    print('max',y.max(),'drops',sum(np.diff(y)<0),'1dB drops',np.where(np.diff(y)<-1)[0])
    for i in [0,1,2,4,8,16,32,63,64,96,127,128,129,160,192,224,254,255]:
        print(i,y[i],round(y[i]-y[255],2),sc[i][-2])

