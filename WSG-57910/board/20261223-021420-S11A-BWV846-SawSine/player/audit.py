"""Audit the hardware recording and command timings without rendering any audio."""
import csv,wave,hashlib, json
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parent.parent
def read(name):return list(csv.DictReader((root/name).open()))
rows=read('events.csv')
out={}
out['groups']=len(rows)
pairs={(int(r[f'w{i}']),int(r[f'v{i}'])) for r in rows for i in range(4) if int(r[f'v{i}'])}
assert pairs=={(2,15),(0,15)}
out['active_pairs']=sorted(pairs)
out['sine_entries']=sum(int(r[f'v{i}'])==15 and int(r[f'w{i}'])==0 and int(prev[f'w{i}'])==2 for prev,r in zip(rows,rows[1:]) for i in range(4))
out['last_command']=float(rows[-1]['end'])
out['seconds_by_score']=int(rows[-1]['tick60'])/60
out['max_polyphony']=max(sum(int(r[f'v{i}'])>0 for i in range(4)) for r in rows)
for key in ('late_ms','update_ms'):
    times=np.array([float(r[key]) for r in rows])
    out[key+'_median_p95_max']=np.round(np.percentile(times,[50,95,100]),3).tolist()
    out[key+'_over_16ms']=int(sum(times>16.66667))
attacks=[0]*4
last=[0]*4
for r in rows:
    for i in range(4):
        v=int(r[f'v{i}'])
        if int(r['attacks'])&(1<<i):
            assert v==15
            attacks[i]+=1
        else:assert 0<=v<=last[i]
        last[i]=v
out['attacks']=attacks
out['final_levels']=last
out['all_full_attack_monotonic']=sum(attacks)==740 and last==[0]*4
pos=np.loadtxt(root/'Bach-S11A.csv',delimiter=',')
out['capture_max_lag']=round(float((pos[:,0]-pos[:,1]).max()),4)
out['capture_flat_intervals']=int(sum(np.diff(pos[:,1])==0))
with wave.open(str(root/'Bach-S11A.wav'),'rb') as f:
    fs=f.getframerate()
    out['capture_length']=f.getnframes()/fs
    x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2)
out['clipped_samples']=np.sum((x==-32768)|(x==32767),axis=0).tolist()
out['clip_pct']=np.round(np.array(out['clipped_samples'])*100/len(x),4).tolist()
out['sha256']=hashlib.sha256((root/'Bach-S11A.wav').read_bytes()).hexdigest()
out['first_note_rms_dBFS']=[]
t=float(rows[0]['end'])
for a in [.03,.18,.36,.49]:
    y=x[round((t+a)*fs):round((t+a+.04)*fs)]
    out['first_note_rms_dBFS'].append(np.round(20*np.log10(y.std(axis=0)/32768+1e-9),1).tolist())
print(json.dumps(out,indent=2))
(root/'audit.json').write_text(json.dumps(out,indent=2))

