"""Offline only. Run python -B 程序/check.py. Do not use -O."""
import contextlib,csv,io,json,wave
from pathlib import Path
import numpy as np
import note,bench,runner
root=Path(__file__).resolve().parents[1]
def store(name,head,data):
    with (root/name).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f); w.writerow(head.split()); w.writerows(data)
def read(p):
    with wave.open(str(p/'capture.wav')) as f:
        assert f.getparams()[:3]==(2,2,48000)
        return np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2)
def get(p,name='log'):
    return json.loads((p/(name+'.json')).read_text())
runs=[];levels=[];phrases=[];recovery=[];paired=[];mapping={}
def match(y):
    # Equal 140 ms middle windows on both boards.
    i=len(y)//2
    y=y[i-3360:i+3360,0].astype(float)/32768
    assert len(y)==6720
    n=len(y);h=np.hanning(n)
    f=np.fft.rfftfreq(n,1/48000)
    z=2*abs(np.fft.rfft((y-y.mean())*h))**2/(n*(h@h))
    def band(k):return round(float(10*np.log10(z[k].sum()+1e-20)),2)
    return [band((f>=380)&(f<440)),band((f>=2000)&(f<5000)),band((f>=200)&(f<20000)&((f<350)|(f>470)))]
old=root/'VMID对照'
base=read(old)
baseLog=get(old)
for p in sorted((root/'记录').iterdir()):
    if not p.is_dir():continue
    mode=(p/'mode.txt').read_text().strip()
    log=get(p); x=read(p); xf=x.astype(float)
    margin=len(x)/48000-log[-1]['u']
    total=0
    assert (p/'restore.txt').read_text().lower().strip()=='ff -> ff'
    assert (p/'idle.txt').read_text().strip()=='e8ff'*16
    assert len(get(p,'preflight'))==32
    for _,_,step,kind,expected_value,a,b in get(p,'preflight'):
        if kind=='idle_D':
            assert a==expected_value==f'{232|step:02X}'
        else:
            assert a==b==('%02X'%bench.w.advance(255,step) if kind=='rom_no_write' else 'FF')
    if mode=='hold':expected=runner.rows(mode)
    elif 'kind' in log[0]:expected=[None]+note.items(mode)+[None]
    else:expected=bench.plan(mode)
    assert len(expected)==len(log)
    for j,r in enumerate(log):
        if mode=='hold':
            v,on,a=expected[j]
            assert a==(p/f'{j}.addr').read_bytes() and r['v']==v and on==r['selected']
            ref=bytes(1)+np.repeat(np.frombuffer(a,np.uint8),2).tobytes()
        elif r.get('kind')=='note':
            assert (r['rep'],r['high'])==expected[j]
            ref=note.phrase(*expected[j])[1]
        elif r.get('kind')=='ramp':
            assert (r['start'],r['v'])==((0,174) if j==0 else (174,0))
            ref=bytes(174)
        else:
            v,ms,k,delay=expected[j]
            assert (v,ms,k,delay)==(r['v'],r['ms'],r['cycles'],r['hold'])
            assert r['prev']==(log[j-1]['v'] if j else 0)
            n=len(bench.ramp(r['prev'],v,ms));assert n==len(r['times'])
            ref=bytes(n)+(np.repeat(np.frombuffer(bench.tone*k+bytes(1),np.uint8),2).tobytes() if k else b'')
        assert (p/f'{j}.read').read_bytes()==ref
        total+=len(ref)
    ok=margin>(1 if 'kind' in log[0] else .10)
    runs.append([p.name,mode,total,round(margin,3),ok,int(abs(xf).max()),int((abs(xf)>=32767).sum())])
    if not ok:continue
    if 'kind' in log[0]:
        with contextlib.redirect_stdout(io.StringIO()): rows=note.analyze(p)
        for j,row in enumerate(rows):
            if row['kind']=='note':
                for w,z in enumerate(row['windows']):phrases.append([mode,j,row['rep'],row['high'],w,*z])
        if mode in ['music','quiet']:
            # Byte-preserving trim, no gain, fades, filters or resampling.
            y=x[round((rows[1]['t']-.08)*48000):round((rows[-2]['u']+.08)*48000)]
            with wave.open(str(root/('试听-'+mode+'.wav')),'wb') as f:
                f.setparams((2,2,48000,0,'NONE','not compressed'));f.writeframes(y.tobytes())
    elif mode!='hold':
        with contextlib.redirect_stdout(io.StringIO()): rows=bench.analyze(p)
        for j,(m,r) in enumerate(zip(rows,log)):
            levels.append([mode,j,r['prev'],r['v'],m['ms'],m['duration'],m['peak'],m['clips'],m['steady_clips'],m['audio'][0],m['tone'][0],m['mid'][0]])
            if mode.startswith('map') and r['cycles']:mapping.setdefault(r['v'],[]).append(m['tone'][0])
            if mode=='match' and r['cycles']:
                oj=j-1 if j<=9 else j+1
                oldrow=baseLog[oj]
                a=match(base[round(48000*oldrow['t']):round(48000*oldrow['u'])])
                b=match(x[round(48000*r['a']):round(48000*r['end'])])
                paired.append([j,oldrow['v'],r['v'],*a,*b,round(b[0]-a[0],2),round((b[1]-b[0])-(a[1]-a[0]),2)])
    if mode in ['rest','music','quiet','slow','shaped']:
        end=log[-1].get('a',log[-1]['u'])
        for i in range(int((len(x)/48000-end)/.2)):
            y=xf[round(end*48000)+9600*i:round(end*48000)+9600*(i+1)]
            m=bench.metrics(y)
            recovery.append([mode,round(.2*i,1),m['audio'][0],m['bass'][0],m['mid'][0]])
store('批次.csv','id mode read_bytes margin_s audio_valid peak fullscale',runs)
store('静态和阶梯.csv','mode segment from to nominal_ms_per_code measured_transition_ms edge_peak edge_clips steady_clips steady_dBFS tone_dBFS mid_dBFS',levels)
store('包络.csv','mode segment rep max_code window tone_dBFS mid_dBFS bass_dBFS body_dBFS',phrases)
store('回零.csv','mode begin_s audio_dBFS bass_dBFS mid_dBFS',recovery)
store('配对.csv','segment VMID_code GND_code old_tone old_mid old_outside new_tone new_mid new_outside tone_delta mid_rel_delta',paired)
store('音量校准.csv','code down_dBFS up_dBFS mean_dBFS',[[k,*v,round(sum(v)/2,3)] for k,v in sorted(mapping.items())])
assert np.allclose([np.mean(mapping[i]) for i in note.codes],note.db)
print('batches',len(runs),'valid',sum(t[4] for t in runs),'bytes',sum(t[2] for t in runs))
for row in runs:print(*row)
print('matched within 1dB',len([t for t in paired if abs(t[-2])<=1]),'median rel mid delta',np.median([t[-1] for t in paired if abs(t[-2])<=1]))
