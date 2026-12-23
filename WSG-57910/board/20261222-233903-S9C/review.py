import wave,csv,numpy as np
from pathlib import Path
count=0
for path in sorted(Path('.').glob('*.wav')):
 t=path.stem
 with wave.open(str(path)) as w:
  assert (w.getnchannels(),w.getframerate(),w.getsampwidth())==(2,48000,2)
  x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
 a=np.loadtxt(t+'.csv',delimiter=',')
 err=max(abs(a[:,0]-a[:,1]))
 rows=list(csv.DictReader(open(t+'-test.csv')))
 print(t,len(rows),'max drift',round(err,4),'clip',np.sum(abs(x)>=32767))
 for r in rows:
  b,o=bytes.fromhex(r['before']),bytes.fromhex(r['actual'])
  n=int(r['mod32']) if int(r['wb']) else 0
  assert o==bytes([(p&224)|((p+n*k)&31) for p,k in zip(b,(4,1,2,3))])+b[4:]
  count+=1
  if err>.05 or r['test'] not in ('quiet','ch1','ch2','ch3','ch0','all'): continue
  lo=int((float(r['start'])+.04)*48000);hi=int((float(r['end'])-.045)*48000)
  assert hi<len(x)
  y=x[lo:hi,0];sp=abs(np.fft.rfft((y-y.mean())*np.hanning(len(y)),48000))*4/len(y)/32768
  def level(f):
   j=f-35+np.argmax(sp[f-35:f+36])
   return (int(j),round(float(20*np.log10(sp[j]+1e-12)),1))
  print(r['test'],int(500+np.argmax(sp[500:])),*[level(f) for f in [2604,5208,7812,10417,15625,20833]])
print('checked',count)
