from pathlib import Path
import csv,wave,numpy as np
for d in [Path('.'),Path('saw')]:
    if not (d/'S11A.wav').exists():continue
    with wave.open(str(d/'S11A.wav')) as f:
        fs=f.getframerate()
        x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2)/32768
    rows=list(csv.DictReader(open(d/'notes.csv')))
    print(d,len(rows),sum(r['ok']=='True' for r in rows),'ok')
    print('peak',np.abs(x).max(axis=0),'rails',np.sum((x==-1)|(x==32767/32768),axis=0))
    print('clips in Ode',np.sum(np.abs(x[int(fs*6.2):])>=.9999,axis=0))
    print('changed',[(r['label'],[(j,hex(a),hex(b)) for j,(a,b) in enumerate(zip(bytes.fromhex(r['seed']),bytes.fromhex(r['actual']))) if a>>4!=b>>4]) for r in rows if r['ok']=='False'])
    if d==Path('saw'):
        a=int(fs*(float(rows[5]['begin'])-.09));b=int(fs*(float(rows[-1]['end'])+.11))
        with wave.open(str(d/'Ode-S11A.wav'),'wb') as f:
            f.setparams((2,2,fs,0,'NONE','not compressed'))
            f.writeframes((x[a:b]*32768).astype('<i2').tobytes())
