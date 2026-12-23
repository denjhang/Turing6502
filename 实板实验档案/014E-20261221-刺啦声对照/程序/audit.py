"""Recheck address readback, trim raw excerpts and measure per-note spectra."""
from pathlib import Path
import csv,wave
import numpy as np
import transient as tr
import dwell,probe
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
    items=(probe if mode in ['ab','ba','env','isolate','swap'] else dwell).plan(mode)
    assert len(l)==len(items)+2
    total=0
    for j,r in enumerate(l):
        if r['kind']=='move':
            ref=bytes(len(probe.c.bench.ramp(r['initial'],r['v'],2.5)))
        else:
            assert tuple(r['row'])==items[j-1]
            a,g=dwell.arrays(r['row'])
            assert (p/f'{j}.addr').read_bytes()==a.tobytes() and (p/f'{j}.gain').read_bytes()==g.tobytes()
            ref=np.repeat(a,2).tobytes()
        assert (p/f'{j}.read').read_bytes()==ref
        total+=len(ref)
    margin=len(x)/48000-l[-1]['u']
    runs.append([p.name,mode,total,round(margin,3),margin>=.5,int((abs(x)*32768>=32767).sum())])
    if margin<.5:continue
    assess(p,x,l,mode)
    if mode in ('piano','chords','soft','lowtime','time','common','width'):
        export(x,l,'试听-'+mode)
for name in ['song','even']:
    p=root/'014D'/name
    x,l=tr.load(p)
    assess(p,x,l,name)
    export(x,l,'原版-'+name)
save('批次','id mode bytes end_margin_s valid clips',runs)
save('频段','mode id segment name window C_or_low E_or_mid G_or_high combined high_median high_P99 high_max mid_median bass_median events avg_per_voice relative_events',data)
print(len(runs),sum(r[4] for r in runs),sum(r[2] for r in runs))
for a in runs:print(*a)
for a in data:
    if a[4]=='all' and a[0] in ['soft','softrev','time','lowtime','piano','chords','common','width']:print(a[0],a[3],*a[5:12],a[14])
for name in ['song','even','piano','chords','common','width']:
    for mode in ['all','tail']:
        series=[a for a in data if a[0]==name and a[4]==mode]
        if not series:continue
        print(name,mode,np.round(np.median([a[8:14] for a in series],axis=0),1),sum(a[14] for a in series))
