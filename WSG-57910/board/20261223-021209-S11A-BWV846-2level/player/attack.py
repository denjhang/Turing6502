from pathlib import Path
import csv, wave, json
import numpy as np
root=Path(__file__).resolve().parents[1]
with (root/'events.csv').open() as f:
    rows=list(csv.DictReader(f))
with wave.open(str(root/'Bach-S11A.wav'),'rb') as f:
    fs=f.getframerate()
    x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2)
pos=np.loadtxt(root/'Bach-S11A.csv',delimiter=',')
start,change,second=[float(r['end']) for r in rows[:3]]
print(rows[:3])
print(pos[:14])
data={}
for key,t in [('saw',start+.015),('square',change+.05),('square_late',second-.1)]:
    y=x[round(t*fs):round((t+.07)*fs),0].astype(float)
    y-=y.mean()
    def db(a):return round(float(20*np.log10(max(a,1e-10))),2)
    z=abs(np.fft.rfft(y*np.hanning(len(y)),n=fs))
    peak=np.argmax(z[220:301])+220
    data[key]=dict(start_s=t,peak_Hz=int(peak),ac_rms_dbfs=db(y.std()/32768),H2_dBc=db(z[2*peak]/z[peak]),H3_dBc=db(z[3*peak]/z[peak]))
print(data)
(root/'first-note.json').write_text(json.dumps(data,indent=2))
