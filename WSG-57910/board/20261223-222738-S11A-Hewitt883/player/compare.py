"""First phrase A/B, measured USB input only. No playback, resynthesis or filtering of the files."""
from pathlib import Path
import numpy as np, wave, csv
import score
root=score.root
notes=score.read()
rows=[]
for version in ('A-saw','B-piano'):
    with wave.open(str(root/version/'Hewitt883.wav'),'rb') as f:
        assert f.getnchannels()==2 and f.getframerate()==48000
        x=np.frombuffer(f.readframes(11*48000),'<i2').reshape(-1,2)[:,0].astype(float)/32768
    # Use the log of the actual capture warmup, allow for fixed ADC latency.
    t0=float(next(line.split()[-1] for line in (root/version.replace('-','_')).with_suffix('.log').read_text(encoding='utf8').splitlines() if 'capture warmup' in line))
    for j in (3,6,8):
        a,end,k,_=notes[j]
        freq=440*2**((k-69)/12)
        for part,ofs,dt in [('body',.19,.18),('tail',.54,.17),('late',.72,.12)]:
            start=t0+round(a*60)/60+ofs
            y=x[round(start*48000):round((start+dt)*48000)]
            win=np.hanning(len(y))
            z=np.abs(np.fft.rfft((y-y.mean())*win,n=48000))*2/win.sum()
            harmonics=np.array([max(z[round(m*freq)-7:round(m*freq)+8]) for m in range(1,9)])
            h1=harmonics[0]
            ratio=np.linalg.norm(harmonics[1:])/max(h1,1e-10)
            clip=int(np.count_nonzero((y>=32767/32768)|(y<=-1)))
            rows.append([version,j+1,k,part,round(20*np.log10(max(h1,1e-10)),2),round(20*np.log10(max(ratio,1e-10)),2),clip])
with (root/'compare.csv').open('w',newline='') as out:
    w=csv.writer(out);w.writerow(['take','note','key','section','fundamental_dBFS','H2_to_H8_relative_dB','rail_samples']);w.writerows(rows)
for row in rows:print(row)
clean={(r[1],r[3]) for r in rows if r[3]=='tail' and r[6]==0}
for r in rows:
    if r[6] or r[4]<-48:clean.discard((r[1],r[3]))
print('paired tails',sorted(clean))
if clean:
    for v in ('A-saw','B-piano'):
        print(v,'median H2-H8 vs H1',np.median([r[5] for r in rows if r[0]==v and (r[1],r[3]) in clean]))
