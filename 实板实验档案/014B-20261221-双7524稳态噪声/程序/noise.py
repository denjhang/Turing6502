"""Offline comparison, 48 kHz stereo, non-overlapping noise and transition metrics."""
from pathlib import Path
import numpy as np
import json,wave,csv
r=Path(__file__).resolve().parents[1]
rows=[]
for mode in ('pilot','compare'):
    for board in ['VMID','GND']:
        p=r/'原始'/board/mode
        with wave.open(str(p/'capture.wav')) as w:
            assert w.getparams()[:3]==(2,2,48000)
            x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2)/32768.
        log=json.loads((p/'log.json').read_text())
        assert len(x)/48000-log[-1]['u']>.1
        code=0
        for i,d in enumerate(log):
            if d['selected']:code=d['v']
            n=9600 if mode=='pilot' else 4800
            start=round(48000*(d['t']+d['u'])/2)-n//2
            assert start/48000-d['t']>.06 and d['u']-(start+n)/48000>.06
            y=x[start:start+n]
            win=np.hanning(n)
            f=np.fft.rfftfreq(n,1/48000)
            z=2*abs(np.fft.rfft((y-y.mean(0))*win[:,None],axis=0))**2/(n*(win@win))
            def band(lo,hi):return 10*np.log10(z[(f>=lo)&(f<hi)].sum(0)+1e-20)
            readings=np.array([band(*v) for v in [(20,20000),(20,200),(200,2000),(2000,5000),(5000,20000),(390,425),(980,1025),(1980,2025)]])
            for q in range(2):
                rows.append([mode,board,i,d['v'],int(d['selected']),code,'LR'[q],start,n,*np.round(readings[:,q],2)])
with (r/'稳态.csv').open('w',newline='') as f:
    writer=csv.writer(f)
    writer.writerow('mode board segment sent WR gain channel start_frame frames hz20_20k hz20_200 hz200_2k hz2k_5k hz5k_20k hz390_425 hz980_1025 hz1980_2025'.split())
    writer.writerows(rows)
for mode in ['pilot','compare']:
    for code in ([0,255] if mode=='pilot' else [0,128,255]):
        for board in ['VMID','GND']:
            sub=[row for row in rows if row[0]==mode and row[1]==board and row[5]==code and row[6]=='L']
            print(mode,code,board,[a[2] for a in sub],np.round(np.median([a[9:] for a in sub],axis=0),2))
            print('broadband', [a[9].item() for a in sub])

