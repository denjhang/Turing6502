import csv,wave,numpy as np
import host as h
with wave.open('S11A.wav') as f:
    fs=f.getframerate()
    x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2)/32768
rows=list(csv.DictReader(open('notes.csv')))
print('peak',np.abs(x).max(axis=0),'clip',np.sum(np.abs(x)>=.9999,axis=0))
def db(y):return np.round(20*np.log10(1e-10+y),1)
print('noise',db(x[int(fs*.25):int(fs*.55)].std(axis=0)))
for row in rows:
    a,b=map(float,[row['begin'],row['end']])
    if row['ok']=='False':
        seed=h.decode(bytes.fromhex(row['seed']));got=h.decode(bytes.fromhex(row['actual']))
        print('fault',row['label'],'K',[(hex(k),hex(k2)) for (k,*_), (k2,*_) in zip(seed,got) if k!=k2])
    if row not in rows[:8] and row['ok']=='True':continue
    y=x[int(fs*(a+.065)):int(fs*(b-.05))]
    if len(y)<2300: continue
    print(row['label'],db(y.std(axis=0)))
    for ch in [0,1]:
        v=y[:,ch]-y[:,ch].mean()
        z=np.abs(np.fft.rfft(v*np.hanning(len(v)),262144))*4/len(v)
        peaks=np.where((z[1:-1]>z[2:])&(z[1:-1]>z[:-2]))[0]+1
        peaks=peaks[peaks>250]
        choice=peaks[np.argsort(-z[peaks])[:7]]
        print(ch, ' '.join('%.2f/%.1f'%(i*fs/262144,db(z[i])) for i in choice))
