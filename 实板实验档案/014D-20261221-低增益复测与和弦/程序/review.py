"""Offline audit for 014D. Run with python -B. No device access."""
import json,csv,wave
import numpy as np
from pathlib import Path
import bench,chord
root=Path(__file__).resolve().parents[1]
def write(name,header,rows):
    with (root/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(header.split());w.writerows(rows)
def read(p):
    with wave.open(str(p/'capture.wav')) as f:
        assert f.getparams()[:3]==(2,2,48000)
        return np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2)
def log(p):return json.loads((p/'log.json').read_text())
def crop(x,p,l):
    start=round(48000*(l[1]['t']-.055));end=round(48000*(l[-2]['u']+.055))
    with wave.open(str(root/('试听-'+p+'.wav')),'wb') as f:
        f.setparams((2,2,48000,0,'NONE','not compressed'))
        f.writeframes(x[start:end].tobytes())
def db(z):return round(float(10*np.log10(np.sum(z)+1e-20)),2)
def spec(y):return chord.spectrum(y.astype(float))
def part(x,a,b):return x[round(48000*a):round(48000*b),0]
sweeps=[];runs=[];notes=[];effects=[];last={}
def sweep(x,l,tag,ident):
    for j,r in enumerate(l):
        if 'cycles' in r and not r['cycles']:continue
        a=r.get('a',r['t']);u=r.get('end',r['u'])
        m=(a+u)/2
        assert u-a>.15
        y=part(x,m-.07,m+.07)
        f,z=spec(y)
        k=(f>=380)&(f<440)
        peak=f[np.argmax(z*k)]
        share=z[abs(f-peak)<12].sum()/z[k].sum()
        sweeps.append([ident,tag,j,r['v'],db(z[k]),db(z[(f>=2000)&(f<5000)]),db(z[(f>=20)&(f<20000)]),round(float(peak),1),round(float(share),3)])
for p in sorted((root/'记录').iterdir()):
    mode=(p/'mode.txt').read_text()
    assert (p/'restore.txt').read_text().strip().lower()=='ff -> ff'
    assert (p/'idle.txt').read_text().strip()=='e8ff'*16
    if not (p/'log.json').exists():
        assert not list(p.glob('*.read'))
        runs.append([p.name,mode,0,'','preflight-only','','']);continue
    l=log(p);x=read(p); xf=x.astype(float)
    total=0;is_tdm='kind' in l[0]
    sequence=chord.plan(mode) if is_tdm else bench.plan(mode)
    assert len(l)==len(sequence)+(2 if is_tdm else 0)
    for j,r in enumerate(l):
        if r.get('kind')=='move':
            ref=bytes(len(bench.ramp(r['initial'],r['v'],2.5)))
        elif is_tdm:
            assert tuple(r['row'])==sequence[j-1]
            a,g=chord.make(r['row'])
            assert (p/f'{j}.addr').read_bytes()==a.tobytes()
            assert (p/f'{j}.gain').read_bytes()==g.tobytes()
            ref=np.repeat(a,2).tobytes()
        else:
            v,ms,k,delay=sequence[j]
            assert (v,ms,k,delay)==(r['v'],r['ms'],r['cycles'],r['hold'])
            assert r['prev']==(l[j-1]['v'] if j else 0)
            n=len(bench.ramp(r['prev'],v,ms));assert n==len(r['times'])
            ref=bytes(n)+(np.repeat(np.frombuffer(bench.tone*k+bytes(1),np.uint8),2).tobytes() if k else b'')
        assert (p/f'{j}.read').read_bytes()==ref
        total+=len(ref)
    margin=len(x)/48000-l[-1]['u']
    ok=margin>(.5 if is_tdm else .1)
    runs.append([p.name,mode,total,round(margin,3),ok,int(abs(xf).max()),int((abs(xf)>=32767).sum())])
    if not ok:continue
    last[mode]=p
    if not is_tdm:
        sweep(x,l,mode,p.name)
        continue
    if mode in ('song','even','post'):crop(x,mode,l)
    if mode=='tune':continue
    levels=[]
    for j,r in enumerate(l[1:-1],1):
        name,ns,g,n,hz=r['row']
        music=mode in ('song','even')
        a,u=r['t'],r['u']
        centers=ns if music else chord.C4
        y=part(x,a+.055,u-.045)
        f,z=spec(y)
        k=[abs(f-c)<12 for c in centers]
        power=[db(z[m]) for m in k]
        peaks=[round(float(f[np.argmax(z*m)]),2) for m in k]
        levels.append(power)
        notes.append([p.name,mode,j,name,round(n/(u-a)),*peaks,*power,db(z[(f>=2000)&(f<5000)]),int((abs(y.astype(float))>=32767).sum())])
    if mode in ['levels','post','tight']:
        delta=np.array(levels[1:4])-np.mean([levels[0],levels[-1]],axis=0)
        for k,j in enumerate([1,2,0]):
            effects.append([p.name,mode,'CEG'[j],*np.round(delta[k],2),round(float(delta[k,j]),2),round(float(max(abs(np.delete(delta[k],j)))),2)])
for m in ['map1','map2','hold']:
    p=root/'原接地对照'/m
    sweep(read(p),log(p),'old_'+m,(p/'id.txt').read_text())
p=root/'VMID对照'
sweep(read(p),log(p),'VMID','1797825505408904800')
write('单音','run mode segment code fundamental_380_440 mid_2k_5k total_20_20k peak_in_band_Hz peak_share',sweeps)
write('批次','run mode bytes margin_seconds valid peak fullscale',runs)
write('和弦','run mode segment name mean_frames_per_voice_s low_Hz middle_Hz high_Hz low_dBFS middle_dBFS high_dBFS mid_2k_5k clips_L',notes)
write('独立音量','run mode softened delta_C delta_E delta_G target_delta max_other_delta',effects)
print('total bytes',sum(a[2] for a in runs),'valid',sum(a[4]==True for a in runs))
for a in runs:print(*a)
for a in effects:print(*a)
for a in notes:
    if a[1] in ('postnull','song','even'):print(*a[1:])

