from pathlib import Path
import numpy as np,wave,json
import sys
p=Path(__file__).resolve().parents[1]/'记录'/sys.argv[1]
with wave.open(str(p/'capture.wav')) as w:
 x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)/32768
t,r=np.loadtxt(p/'capture.csv',delimiter=',').T
print('end',t[-1],r[-1],'gap',max(t-r),'restore',(p/'restore.txt').read_text(),'clips',np.sum((x>=32767/32768)|(x<=-1),axis=0),'peak',20*np.log10(np.max(abs(x))))
for j,l in enumerate(json.loads((p/'log.json').read_text())):
 assert (p/f'{j}.bin').read_bytes()==bytes(128+((i*l['step'])&31) for i in range(l['n']))
 a,b=np.interp([l['t']+.15,l['u']-.15],t,r)
 y=x[int(a*48000):int(b*48000),0]
 if len(y)<4800:continue
 v=abs(np.fft.rfft((y-y.mean())*np.hanning(len(y)),96000))*4/len(y)
 f=np.argmax(v[630:1900])+630
 print(l['label'],round(a,2),round(b,2),'peakHz',f/2,'peakDB',round(20*np.log10(v[f]),2),'band350-460Hz',round(20*np.log10(np.linalg.norm(v[700:920])/np.sqrt(1.5*96000/len(y))),2))

