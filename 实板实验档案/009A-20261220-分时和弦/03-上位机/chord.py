"""009A, single ROM only. One address per slot, no sample summing."""
from play import board,take,quiet_points,OUT,rom
import numpy as np
import sys

F=np.array([261.625565,329.627557,391.995436])
RATE=8205
N=6480
# Slots always have the same duration. '-' substitutes a zero-deviation address.
patterns={'000':'------','200':'C--C--','020':'-E--E-','002':'--G--G',
          '222':'CEGCEG','122':'CEG-EG','212':'CEGC-G','221':'CEGCE-',
          '321':'CECGCE','132':'EGECEG','213':'GCGEGC'}
groups={'base':['000','200','020','002','222','000'],
        'half':['222','122','212','221','222'],
        'rotate':['222','321','132','213','222']}
def make(name,notes=F):
    pattern=patterns[name]
    assert ''.join(str(pattern.count(v)) for v in 'CEG')==name
    table=quiet_points()
    steps=[round(f*(1<<20)/RATE) for f in notes]
    buf=bytearray()
    for i in range(N):
        v=pattern[i%6]
        if v=='-': buf.append(0)
        else:
            phase=(steps['CEG'.index(v)]*i)&0xfffff
            buf.append(table[phase>>15])
    return bytes(buf)
if __name__=='__main__' and len(sys.argv)==3 and sys.argv[1]=='--wave-26':
    name=sys.argv[2]
    seq=[(k,True,make(k)) for k in groups[name]]
    with board() as dev:
        dev.setTimeouts(4000,4000)
        dest=take(dev,name,seq)
    print(dest)
