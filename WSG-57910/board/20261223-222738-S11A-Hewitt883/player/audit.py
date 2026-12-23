"""Read-only audit of the local MIDI, register commands and optional USB capture."""
from pathlib import Path
import csv, json, wave, hashlib, collections
import numpy as np
import score
import ode;root=score.root
src=Path((root/'source.txt').read_text(encoding='utf8').strip())
assert hashlib.sha256(src.read_bytes()).hexdigest()==(root/'source.sha256').read_text()
notes=ode.notes;root=root/('A-saw' if ode.reference else 'B-piano')
keys=collections.Counter((round(a*60),k) for a,e,k,v in notes)
levels=[0]*4
events=[]
ends=[0]*4
attacks=collections.Counter()
with (root/'commands.csv').open() as f:
    for r in csv.DictReader(f):
        tick,i,k,step,p,on=[int(r[v]) for v in ['tick60','voice','midi','step','packed','attack']]
        assert (p==0 or (p>>4) in (0,2,3)) and (p&15)<=15
        assert step==round((440*2**((k-69)/12))*2**20/(4000000/168))
        if on:
            assert p==(47 if ode.reference else 63)
            keys[tick,k]-=1
            attacks[i]+=1
        else:
            assert levels[i]>(p&15)
        levels[i]=p&15
        ends[i]=step
        events.append(tick)
assert sum(attacks.values())==len(notes) and not any(levels)
info=dict(notes=len(notes),attacks=dict(attacks),commands=len(events),groups=len(set(events)),shifted=sum((+keys).values()),end_steps=ends)
print('Commands',info)
if not (root/'result.json').exists():raise SystemExit
res=json.loads((root/'result.json').read_text())
info['end_steps_ok']=ends==res['observed']
info['same']=res['same']
read=bytes.fromhex(res['first_read'])
info['volume_bytes']=list(read[20:24])
info['nonzero_guard']={i:v for i,v in enumerate(read) if i>=24 and v}
info['seconds']=res['wall_s']
with wave.open(str(root/'Hewitt883.wav'),'rb') as wav:
    assert wav.getparams()[:3]==(2,2,48000)
    info['record_seconds']=wav.getnframes()/48000
    pk=np.zeros(2);clips=np.zeros(2,dtype='int64')
    levels=[]
    while True:
        raw=wav.readframes(48000)
        if not raw:break
        x=np.frombuffer(raw,'<i2').reshape(-1,2).astype('float64')
        clips+=((x>=32767)|(x<=-32768)).sum(0)
        pk=np.maximum(pk,np.abs(x).max(0))
        levels.append([len(levels),*(20*np.log10(np.maximum(1e-10,x.std(0)/32768))).round(3)])
    info['clip_samples']=clips.tolist()
    info['peak_dbfs']=(20*np.log10(pk/32768)).round(3).tolist()
    with (root/'levels.csv').open('w',newline='') as out:
        w=csv.writer(out);w.writerow(['s','L_rms_dBFS','R_rms_dBFS']);w.writerows(levels)
a=np.loadtxt(root/'Hewitt883.csv',delimiter=',')
info['capture_clock_max_gap_s']=float(np.max(np.diff(a[:,1])))
info['capture_clock_max_offset_s']=float(np.max(np.abs(a[:,0]-a[:,1])))
info['capture_clock_last_offset_s']=float(a[-1,0]-a[-1,1])
print(info)
(root/'audit.json').write_text(json.dumps(info,indent=2))

