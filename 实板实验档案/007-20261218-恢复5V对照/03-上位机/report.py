from cycle import series,OUT,measure
import numpy as np, wave, csv, json
from collections import defaultdict
d=OUT.parent
seq=[x for _,x in series('levels16')]
z=np.arange(2048)
h=np.hanning(2048)*np.exp(-2j*np.pi*261.63*z/8204)
digit=np.array([abs((np.frombuffer(x,'u1').astype(float)-128)@h) for x in seq])
digit/=digit[-1]
ideal=np.arange(16)/15
def err(a):return 100*np.mean(a[4:]**2)**.5
print('digital',digit.round(3),err(digit-ideal))
data=defaultdict(list)
with (d/'metrics.csv').open('w',newline='') as f:
 w=csv.writer(f)
 w.writerow(['voltage','mid','name','order','peak','clipped','dB_vs_silent','rmse_pp','vs_digital_pp','full_amplitude','silent_amplitude',*range(16)])
 for folder,volt in ((d/'05-上轮2V5','2.5V'),(OUT,'5V')):
  for p in sorted(folder.glob('*.json')):
   if not p.name.startswith(('cycle','levels16')):continue
   m=json.loads(p.read_text())
   with wave.open(str(p.with_suffix('.wav'))) as wf:
    assert (wf.getframerate(),wf.getnchannels(),wf.getsampwidth())==(48000,2,2)
    x=np.frombuffer(wf.readframes(wf.getnframes()),'<i2').reshape(-1,2).astype(float)
   pk=int(abs(x).max())
   clip=int((abs(x)>=32767).sum())
   if isinstance(m,list):
    mid=m[0]['mid']
    assert len(m)==32 and [b['v'] for b in m]==[*range(16),*range(15,-1,-1)]
    for j,b in enumerate(m):
     r=p.with_suffix('.'+str(j)+'.bin').read_bytes()
     assert r[::2]==r[1::2]==bytes(i+mid-128 for i in seq[b['v']])
    groups=[(q,[(b['start']+.025,b['end']) for b in part]) for q,part in [('up',m[:16]),('down',m[16:][::-1])]]
    end=m[-1]['end']
   else:
    mid=128
    r=p.with_suffix('.bin').read_bytes()
    assert r[::2]==r[1::2]==p.with_suffix('.input').read_bytes()==b''.join(seq)
    groups=[('bulk',[(m['start']+k*2048/8204+.073,m['start']+(k+1)*2048/8204) for k in range(16)])]
    end=m['start']+m['total']
   if len(x)/48000<end or clip:print('invalid',p.name);continue
   for q,marks in groups:
    a=np.array([measure(x[:,0],t,u,261.63)[0] for t,u in marks])
    bg=np.median(a[:4])
    ratio=20*np.log10(a[-1]/bg)
    norm=a/a[-1]
    valid=ratio>=12
    w.writerow([volt,mid,p.stem,q,pk,clip,ratio,err(norm-ideal) if valid else '',err(norm-digit) if valid else '',a[-1],bg,*a])
    data[volt,mid,q=='bulk'].append((ratio,err(norm-ideal),err(norm-digit),norm))
with (d/'curves.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['voltage','mid',*range(16)]);w.writerow(['digital',128,*digit])
 for (v,k,b),records in data.items():
  t=np.array([r[:3] for r in records])
  print(v,k,'bulk' if b else 'cycles',len(records),'dB',t[:,0].round(2),'err',t[:,1].round(2) if min(t[:,0])>=12 else 'NA','mean',t.mean(0).round(3) if min(t[:,0])>=12 else 'NA')
  if not b and min(t[:,0])>=12:w.writerow([v,k,*np.mean([r[-1] for r in records],axis=0)])
