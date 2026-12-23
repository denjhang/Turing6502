from pathlib import Path
import csv,wave
from collections import Counter
import numpy as np
def load(path):
 with path.open() as f:
  rows=list(csv.DictReader(f))
  for r in rows:
   assert r['result']=='1',r
   b,y=map(bytes.fromhex,(r['before'],r['after']))
   n=int(r['frames_mod32'] or 0)
   assert (r['wb']=='1' or n==0)
   assert bytes([(x&224)|((x+n*k)%32) for x,k in zip(b,(4,1,2,3))])+b[4:]==y,r
  return rows
for path in [Path('digital.csv'),*sorted(Path('.').glob('*-test.csv'))]:
 rows=load(path)
 print(path,Counter(r['wb'] for r in rows),'live changed',sum(r['wb']=='1' and r['after']!=r['before'] for r in rows))
 if path.name=='digital.csv':
  print(next(r for r in rows if r['test']=='60s'))
  continue
 for wav in sorted(Path('.').glob(path.name.split('-')[0]+'-*.wav')):
  drift=np.loadtxt(wav.with_suffix('.csv'),delimiter=',')
  error=max(abs(drift[:,0]-drift[:,1]))
  with wave.open(str(wav)) as w:
   assert (w.getframerate(),w.getsampwidth(),w.getnchannels())==(48000,2,2)
   x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
  print(wav.stem,'lag_ms',round(error*1000,1),'clip',np.sum(abs(x)>=32767))
  if error>.045:continue
  for r in rows:
   if not r['test'].startswith(wav.stem+'-'): continue
   a=int((float(r['start'])+.04)*48000)
   b=int((float(r['start'])+float(r['duration'])-.05)*48000)
   assert b<=len(x)
   y=x[a:b,0]
   sp=np.abs(np.fft.rfft((y-y.mean())*np.hanning(len(y)),48000))*4/len(y)/32768
   j=500+np.argmax(sp[500:])
   ch=int(wav.stem.split('-')[1])
   f=round((4,1,2,3)[ch]*4e6/48/32)
   print(r['test'].split('-',3)[3],j,round(float(20*np.log10(sp[j]+1e-10)),1),round(float(20*np.log10(max(sp[f-40:f+41])+1e-10)),1))
