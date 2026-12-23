import numpy as np,wave,csv
from pathlib import Path
p=Path(__file__).resolve().parent
for wav in sorted(p.glob('board-*.wav')):
    t=int(wav.stem.split('-')[1])
    log=max(x for x in p.glob('bursts-*.csv') if int(x.stem.split('-')[1])<t)
    with wave.open(str(wav)) as w:
        assert w.getframerate()==48000
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    dif=np.loadtxt(wav.with_suffix('.csv'),delimiter=',')
    print(wav.name,'drift max(s)',round(np.max(abs(dif[:,0]-dif[:,1])),3),'clip',np.sum(abs(x)>=32767))
    if np.max(abs(dif[:,0]-dif[:,1]))>.08: continue
    for row in csv.DictReader(log.open()):
        a=float(row['start']);b=a+float(row['duration'])
        y=x[int((a+.045)*48000):int((b-.028)*48000),0]
        peak=abs(np.fft.rfft((y-y.mean())*np.hanning(len(y)),48000))*4/len(y)
        def db(h,band=45):return round(float(20*np.log10(max(peak[h-band:h+band])/32768)),1)
        print(row['item'],np.argmax(peak[160:])+160, 'dBFS',db(495 if row['pad']=='4958' else 2450) if row['item'].startswith(('w','g')) else [db(f) for f in (920,1840,2760,3680)],'peak',int(max(abs(y))))



