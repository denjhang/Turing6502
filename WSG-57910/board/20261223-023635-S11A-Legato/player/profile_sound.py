from pathlib import Path
import sys,wave,numpy as np,re
root=Path(__file__).resolve().parents[1]
name=sys.argv[1]
with wave.open(str(root/(name+'.wav')),'rb') as f:x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2)[:,0]/32768.
for l in (root/(name+'.txt')).read_text(encoding='utf-16' if (root/(name+'.txt')).read_bytes()[:2]==b'\xff\xfe' else 'utf-8-sig').splitlines():
    if not re.match('^[03] (run|rewrite|hold) ',l):continue
    c,tag,a,b=l.split()
    u=x[round((float(a)+.09)*48000):round((float(b)-.07)*48000)]
    spec=np.abs(np.fft.rfft(np.hanning(len(u))*(u-u.mean()),n=48000))
    pk=420+np.argmax(spec[420:460])
    db=lambda x:round(float(20*np.log10(max(1e-9,x))),2)
    ph=np.angle((u[:len(u)//480*480]*np.exp(-2j*np.pi*pk*np.arange(len(u)//480*480)/48000)).reshape(-1,480).sum(axis=1))
    err=np.diff(np.unwrap(ph))
    harm=np.arange(1,21)*pk
    gap=np.abs(np.arange(48000//2+1)[:,None]-harm).min(axis=1)
    off=np.linalg.norm(spec[(gap>25)&(np.arange(len(spec))>100)&(np.arange(len(spec))<8500)])/np.linalg.norm(spec[100:8500])
    print(c,tag,pk,'Hz side40',db(max(spec[pk-40],spec[pk+40])/spec[pk]),'off',db(off),'phase p95/max',np.round(np.percentile(abs(err),[95,100]),3),'rms',db(u.std()))
