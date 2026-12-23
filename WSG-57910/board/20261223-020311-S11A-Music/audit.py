from pathlib import Path
import csv, wave, numpy as np
for d in [Path('.'),Path('saw'),Path('take3')]:
    if not (d/'S11A.wav').exists():continue
    with wave.open(str(d/'S11A.wav')) as f:
        fs=f.getframerate()
        x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2)
    rows=list(csv.DictReader(open(d/'notes.csv')))
    clk=np.loadtxt(d/'S11A.csv',delimiter=',')
    print(d,len(rows),sum(r['ok']=='True' for r in rows),'ok','lag range',np.round((clk[:,0]-clk[:,1]).min(),3),np.round((clk[:,0]-clk[:,1]).max(),3))
    print('peak',np.abs(x.astype(int)).max(axis=0),'rails',np.sum((x==-32768)|(x==32767),axis=0))
    print('changed',[(r['label'],[(j,hex(a),hex(b)) for j,(a,b) in enumerate(zip(bytes.fromhex(r['seed']),bytes.fromhex(r['actual']))) if a>>4!=b>>4]) for r in rows if r['ok']=='False'])
    a=int(fs*(float(rows[5]['begin'])-.15));b=int(fs*(float(rows[-1]['end'])+.14))
    if len(x)<b or max(clk[:,0]-clk[:,1])>.25:
        print('short recording, skip');continue
    with wave.open(str(d/'Ode-S11A-complete.wav'),'wb') as f:
        f.setparams((2,2,fs,0,'NONE','not compressed'))
        f.writeframes(x[a:b].tobytes())
    print('Ode rails',np.sum((x[a:b]==-32768)|(x[a:b]==32767),axis=0))
