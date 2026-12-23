"""Replay analysis only, no GPIO or audio playback."""
import wave,json
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[1]/'实板实验档案'
def bands(path,t,notes):
    with wave.open(str(path)) as w:
        assert w.getparams()[:3]==(2,2,48000)
        w.setpos(round(t*48000))
        v=np.frombuffer(w.readframes(8640),'<i2').reshape(-1,2)[:,0].astype(float)
        assert len(v)==8640
    z=abs(np.fft.rfft((v-v.mean())*np.hanning(len(v))))**2
    f=np.fft.rfftfreq(len(v),1/48000)
    ref=z[np.min(abs(f[:,None]-np.array(notes)),axis=1)<16].sum()
    return 10*np.log10([z[(f>=lo)&(f<hi)].sum()/ref for lo,hi in [(2000,5000),(5000,10000)]])
for path in sorted(root.glob('007-*/*/cycle128*.json')):
    log=json.loads(path.read_text())
    for i in range(16):
        d=path.with_suffix(f'.{i}.bin').read_bytes()
        assert d[::2]==d[1::2] and len(d)==4096
        print(path.stem,i,sorted(set(d)),bands(path.with_suffix('.wav'),log[i]['start']+.04,[261.63]).round(1) if i>=4 else 'silent code')
p=next(root.glob('009A-*/*/pair-1797781052444621400'))
for r in json.loads((p/'log.json').read_text()):
    print('009A',r['delay'],bands(p/'capture.wav',r['t']+.11,[261.63,329.63,392]).round(1))
for run in ['1797792355111765000','1797792363654801900','1797792666050727400']:
    p=next(root.glob('013*/*/'+run))
    log=json.loads((p/'log.json').read_text())
    for t in (.06,.91):
        print(run,t,np.median([bands(p/'capture.wav',r['t']+t,r['notes']) for r in log],axis=0).round(1))
