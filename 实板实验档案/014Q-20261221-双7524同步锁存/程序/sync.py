"""014Q only. U5-12/13 and U7-12/13 share D6/D5, no 4066."""
import csv,sys
from pathlib import Path
import numpy as np
import saw as s
import bands
root=s.root
old=next(root.parent.glob("014O-*"))
def replay(key):
    with (old/'results.csv').open() as f:
        row=next(r for r in csv.DictReader(f) if r['key']==key and r['valid']=='1')
    path=old/'记录'/row['batch']
    a,v=(np.fromfile(path/(name+'.bin'),'u1') for name in ['phase','gain'])
    assert len(v)==len(a) and len(v)%168000==0 and 64<=a.min()<=a.max()<96
    table=np.zeros((96,256,86),'u1')
    for x in range(64,96):
        for g in range(256):
            cmd=s.slot(x,g,'post')
            s.check(cmd,x,g)
            table[x,g]=np.frombuffer(cmd,'u1')
    n=len(a)//168000
    s.b.stream=s.stream
    print('PLAY',key,'source',row['batch'],flush=True)
    p=s.b.play(key,(table,list(zip(np.split(a,n),np.split(v,n)))))
    saved=(p/'restore.txt').read_text().split(' -> ')
    assert int(saved[0],16)==int(saved[1],16)
    for name in ['phase.bin','gain.bin']:
        assert (path/name).read_bytes()==(p/name).read_bytes()
    t,r=np.loadtxt(p/'capture.csv',delimiter=',').T
    print('restored',saved,'lag',round(max(t-r),4),'bands',bands.peaks(bands.audio(p)),flush=True)
if __name__=='__main__':
    if not __debug__ or sys.argv[1:2]!=['--sync-26'] or any(k not in list('ABCDEFGH') for k in sys.argv[2:]):
        raise SystemExit('Requires --sync-26 and case IDs')
    for k in sys.argv[2:]:replay(k)
