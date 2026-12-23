"""Offline recording comparison. No FTDI access."""
from pathlib import Path
import hashlib,csv,json
import numpy as np
import bands
root=bands.root
old=next(root.parent.glob('014O-*'))
expected={}
out=[]
for d in (old,root):
    for row in csv.DictReader((d/'results.csv').open()):
        mode=row['key']
        if mode not in ['A','B','F','G','H','N','Fref']:continue
        p=d/'记录'/row['batch']
        ref='F' if mode in ('N','Fref') else mode
        stream=tuple(hashlib.sha256((p/f).read_bytes()).hexdigest() for f in ('phase.bin','gain.bin'))
        if d==old:
            expected.setdefault(ref,stream)
        assert expected[ref]==stream
        if row['valid']!='1':continue
        y=bands.audio(p)
        lo,hi,delta=bands.peaks(y)
        out.append([d.name[:4],mode,p.name,row['hits'],row['hi99'],row['music'],lo,hi,delta,row['hz']])
with (root/'comparison.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['board','case','batch','hits','hi99','rms','270-360','410-540','diff','slots_per_sec'])
    w.writerows(out)
for line in out:print(*line)
rows=list(csv.DictReader((root/'results.csv').open()))
print('batches',len(rows),'valid',sum(int(r['valid']) for r in rows),'double reads (bytes)',sum(int(r['bytes']) for r in rows))
