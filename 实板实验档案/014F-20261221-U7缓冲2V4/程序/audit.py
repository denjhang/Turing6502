"""Recheck address readback, trim raw excerpts and measure per-note spectra."""
from pathlib import Path
import csv,wave
import numpy as np
import transient as tr
import dwell,probe,buffer
root=tr.root
runs=[];data=[]
def save(name,header,rows):
    with (root/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(header.split());w.writerows(rows)
def export(x,l,name):
    a=round(48000*(l[1]['t']-.04))
    b=round(48000*(l[-2]['u']+.04))
    with wave.open(str(root/(name+'.wav')),'wb') as f:
        f.setparams((2,2,48000,0,'NONE','not compressed'))
        f.writeframes((x[a:b]*32768).astype('<i2').tobytes())
def assess(p,x,l,mode):
    for j,r in enumerate(l):
        if r.get('kind')=='move':continue
        name,notes,g,n,hz=r['row']
        ns=notes if max(notes)>0 else probe.c.C4
        for kind,t0,t1 in [('all',r['t']+.05,r['u']-.05),('tail',r['t']+.62*(r['u']-r['t']),r['u']-.05)]:
            y=x[round(t0*48000):round(t1*48000),0]
            lo,mid,h=tr.windows(y)
            f,z=probe.c.spectrum(y*32768)
            db=lambda k:round(float(10*np.log10(z[k].sum()+1e-20)),2)
            peaks=[db(abs(f-c)<12) for c in ns]
            tones=np.any([abs(f-c)<12 for c in ns],axis=0)
            v=np.round([np.median(h),np.percentile(h,99),h.max(),np.median(mid),np.median(lo)],2).tolist()
            data.append([mode,p.name,j,name,kind,*peaks,db(tones),*v,len(tr.peaks(h)),round(n/(r['u']-r['t'])),len(tr.peaks(h,-np.inf))])
for p in sorted((root/'记录').iterdir()):
    if not (p/'restore.txt').exists(): continue
    mode=(p/'mode.txt').read_text()
    assert (p/'restore.txt').read_text().strip().lower()=='ff -> ff'
    assert (p/'idle.txt').read_text().strip()=='e8ff'*16
    if not (p/'log.json').exists():
        assert not list(p.glob('*.read'))
        runs.append([p.name,mode,0,'preflight-only',False,0])
        continue
    x,l=tr.load(p)
    items=buffer.plan(mode)
    levels=mode in ('fall24','rise24')
    assert len(l)==len(items)+(0 if levels else 2)
    total=0
    for j,r in enumerate(l):
        if levels:
            assert tuple(r[k] for k in ('v','ms','cycles','hold'))==items[j]
            ref=bytes(len(probe.c.bench.ramp(r['prev'],r['v'],r['ms'])))
            if r['cycles']:
                a=probe.c.bench.tone*r['cycles']+bytes(1)
                ref+=np.repeat(np.frombuffer(a,np.uint8),2).tobytes()
        elif r['kind']=='move':
            ref=bytes(len(probe.c.bench.ramp(r['initial'],r['v'],2.5)))
        else:
            assert tuple(r['row'])==items[j-1]
            a,g=dwell.arrays(r['row'])
            assert (p/f'{j}.addr').read_bytes()==a.tobytes() and (p/f'{j}.gain').read_bytes()==g.tobytes()
            ref=np.repeat(a,2).tobytes()
        assert (p/f'{j}.read').read_bytes()==ref
        total+=len(ref)
    margin=len(x)/48000-l[-1]['u']
    limit=.10 if levels else .5
    runs.append([p.name,mode,total,round(margin,3),margin>=limit,int((abs(x)*32768>=32767).sum())])
    if margin<limit or levels:continue
    assess(p,x,l,mode)
    count=sum(b[1]==mode and b[4] for b in runs)
    export(x,l,'试听-'+mode+('' if count==1 else '-'+str(count)))
save('批次','id mode bytes end_margin_s valid clips',runs)
save('频段','mode id segment name window C_or_low E_or_mid G_or_high combined high_median high_P99 high_max mid_median bass_median events avg_per_voice relative_events',data)
print(len(runs),sum(r[4] for r in runs),sum(r[2] for r in runs))
for a in runs:print(*a)
for a in data:
    if a[4]=='all' and a[0] in ['match','reverse','louder']:print(a[0],a[3],*a[5:12],a[14])
for name in ['song','curved','shared','balanced']:
    for mode in ['all','tail']:
        series=[a for a in data if a[0]==name and a[4]==mode]
        if not series:continue
        print(name,mode,np.round(np.median([a[8:14] for a in series],axis=0),1),sum(a[14] for a in series))
