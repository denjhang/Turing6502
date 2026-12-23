from pathlib import Path
import csv,math,wave
import numpy as np
r=Path(__file__).resolve().parents[1]/'04-原始数据'
def db(m):return round(20*math.log10(max(m/32768,1.e-10)),2)
for wav in r.glob('dds-*.wav'):
 with wave.open(str(wav),'rb') as w:
  sr=w.getframerate()
  x=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').reshape(-1,2).astype(float)
 rows=list(csv.DictReader(wav.with_suffix('.csv').open()))
 assert len(rows)==3072
 print('peak',abs(x).max(0),'clipped',int((abs(x)>=32767).sum()))
 for name in ['mute','tone1','tone2','tone3']:
  z=[t for t in rows if t['section']==name]
  assert len(z)==768
  step=int(z[0]['step'])
  for i,t in enumerate(z):
   ph=((i+1)*step)%1048576
   assert int(t['phase'])==ph and int(t['index'])==ph//32768
   for j,k in enumerate(['lo','mid','hi']):
    assert int(t[k+'1'])==int(t[k+'2'])==ph//(256**j)%256
   assert int(t['sample'])==int(t['before_cs'])==int(t['after_cs'])==128+round(2*math.sin(math.tau*(ph//32768)/32))
  times=np.array([float(t['s_after']) for t in z])
  a=x[round((times[0]+.15)*sr):round((times[-1]-.15)*sr)]
  a=a-a.mean(0)
  f=np.fft.rfftfreq(131072,1/sr)
  y=abs(np.fft.rfft(a*np.hanning(len(a))[:,None],n=131072,axis=0))*4/len(a)
  target=step/2048
  print(name,'target Hz',round(target,3),'phase wraps',step*768//1048576,'longest interval ms',round(max(np.diff(times))*1000,3))
  for j in (0,1):
   k=np.argmax(y[:,j]*(f>25))
   print('LR'[j],'peak Hz',round(f[k],3),'peak dBFS',db(y[k,j]),'in-band +/-3Hz dBFS',db(y[abs(f-target)<3,j].max()))
 print('3072 phase and sample pairs OK; 24576 byte reads verified')
