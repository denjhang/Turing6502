"""MIDI type 1, single performance track. No external synthesizer."""
from pathlib import Path
import struct,collections
root=Path(__file__).resolve().parents[1]
def read():
    data=Path((root/'source.txt').read_text(encoding='utf8').strip()).read_bytes()
    assert data[:4]==b'MThd' and struct.unpack('>IHHH',data[4:14])==(6,1,2,384)
    assert data[22:29]==bytes.fromhex('00ff510307a120')
    seq=data[41:]
    assert seq[:4]==b'MTrk'
    i=8
    def vl():
        nonlocal i
        v=0
        while True:
            b=seq[i];i+=1
            v=v*128+b%128
            if b<128:return v
    tick=0
    notes=[]
    down=collections.defaultdict(list)
    while i<len(seq):
        tick+=vl()
        if seq[i]>=128:
            status=seq[i];i+=1
        if status==255:
            tag=seq[i];i+=1
            assert tag!=81
            n=vl();i+=n;continue
        if status>>4 in (11,12):
            assert status==176 and seq[i]==64
            i+=2;continue
        assert status>>4 in (8,9),(hex(status),tick,seq[i-4:i+8])
        k,v=seq[i:i+2];i+=2
        if status>>4==9 and v:
            down[k].append((tick,v))
        else:
            t,vel=down[k].pop(0)
            notes.append((t/768,tick/768,k,vel))
    assert not any(down.values())
    return sorted(notes)
if __name__=='__main__':
    q=read()
    print(len(q),q[:5],q[-6:],max(n[1] for n in q),min(n[3] for n in q),max(n[3] for n in q))
    print(collections.Counter(sum(x[0]<=t<x[1] for x in q) for t,*_ in q))
    print(next(t for t,*_ in q if sum(x[0]<=t<x[1] for x in q)>=4))

