import play as g
from audit import audit
from pathlib import Path
import numpy as np,json
root=g.root
plan=json.loads((root/'edits.json').read_text())
main=root/'记录'/plan['main']
fs=51800
src=(main/'index.bin').read_bytes()
assert len(src)==fs*4*118
g.b.stream=g.stream
for begin,end in plan['ranges']:
    for trial in range(4):
        pkt=[]
        for i in range(begin,end):
            a=src[i*fs*4:(i+1)*fs*4]
            pkt.append((a,g.b.LUT[np.frombuffer(a,dtype=np.uint8)].tobytes()+b'\x87'))
        p=g.b.play(f'patch-{begin}-{end}',(fs,pkt,255))
        assert (p/'index.bin').read_bytes()==src[begin*fs*4:end*fs*4]
        audit(p)
        r=json.loads((p/'audit.json').read_text())
        if not r['suspectHostSeconds'] and abs(r['clockgap'])<.13 and max(r['estimatedPeak4x'])<-0.6:
            (root/f'patch{begin}.txt').write_text(p.name)
            break
    else: raise RuntimeError('capture stalled')


