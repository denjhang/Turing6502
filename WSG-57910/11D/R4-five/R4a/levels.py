"""R4a on the bench. Hold CH2 K and switch only its volume, with five-channel double reads."""
import argparse
from pathlib import Path
import sys
import time
import wave
import json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from bench_five import CH, board, step
from tones_five import capture

def run(location):
    with board(location,'levels','R4a') as p:
        k=[0]*5
        c=2
        p.key(c,77)
        k[c]=step(77)
        p.check('pitch',k)
        p.record(dict(stage='setup',voice=c,hz=k[c]*4e6/210/2**20))
        with capture(p.path.with_suffix('.wav')) as pos:
            p.audible=True
            for vol in (0,1,2,4,0,4,2,1,0):
                p.req(c,5,vol)
                tones=[0]*5
                tones[c]=(128|vol) if vol else 0
                p.check('before',k,tones,level=vol)
                a=pos()
                time.sleep(1.2)
                b=pos()
                if abs(b-a-1.2)>.075:
                    raise IOError('capture timing')
                p.record(dict(stage='window',level=vol,start=a,end=b))
                p.check('after',k,tones,level=vol)
            p.audible=False
    return p.path

def measure(path):
    rows=[json.loads(l) for l in path.read_text(encoding='utf8').splitlines()]
    assert rows[-1]['stage']=='complete'
    f0=next(r['hz'] for r in rows if r.get('stage')=='setup')
    with wave.open(str(path.with_suffix('.wav')),'rb') as w:
        sr=w.getframerate()
        assert sr==48000 and w.getsampwidth()==2 and w.getnchannels()==2
        raw=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2)
    yield f'{path.name} CH2 target {f0:.4f} Hz. Other four channels silent.'
    yield 'Steady Hann peak within 2 Hz. Trim first 200, last 100 ms. L/R dBFS.'
    yield f'Rail samples {(raw==-32768).sum()+(raw==32767).sum()}'
    for r in rows:
        if r.get('stage')!='window':continue
        a,b=round((r['start']+.2)*sr),round((r['end']-.1)*sr)
        assert a<b<=len(raw)
        y=raw[a:b]/32768
        win=np.hanning(len(y))
        sp=abs(np.fft.rfft((y-y.mean(axis=0))*win[:,None],1<<18,axis=0))
        f=np.fft.rfftfreq(1<<18,1/sr)
        db=20*np.log10(sp[abs(f-f0)<=2].max(axis=0)*2/win.sum()+1e-12)
        yield f"v={r['level']}  {db[0]:6.1f}  {db[1]:6.1f}"

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    g=ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--r4a-location',type=int)
    g.add_argument('--analyze',type=Path)
    a=ap.parse_args()
    log=a.analyze or run(a.r4a_location)
    output='\n'.join(measure(log))+'\n'
    if not a.analyze:log.with_suffix('.txt').write_text(output,encoding='utf8')
    print(output)
