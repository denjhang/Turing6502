"""Exercise U4 at the U5 rising edge with the existing R2 board model."""
import json
import sys
from pathlib import Path
from hashlib import sha256

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]/'docs/s11a'))
import test_small_patch as sim
from pitch_order import plan


def verify(v3=False):
    if not __debug__:
        raise RuntimeError('Enable assertions')
    folder = HERE/'Inst16_v3' if v3 else HERE
    digest, name = (folder/'SHA256SUMS.txt').read_text().split()
    data = (folder/name).read_bytes()
    assert sha256(data).hexdigest() == digest
    tables = json.loads((folder/'waves.json').read_text())
    u4 = sim.compile_rom(4, data.__getitem__)
    b = sim.Model()
    seen = set()
    for ch in range(4):
        for slot in range(16):
            tone = (slot%8)*16+15
            b.send(ch,5,tone)
            k = (1 if slot<8 else -1)*(1<<15) % (1<<20)
            for op,v in plan(b.k[ch],k):
                b.send(ch,op,v)
            assert b.k[ch]==k
            for _ in range(32):
                b.run((42*ch+36-b.t)%168)
                old = (b.phase[ch]-k)%(1<<20)
                phase = old>>15
                pos = phase if slot<8 else -phase%32
                value = u4(b.q,b.x,b.p,b.d,b.h,b=b.mem[20+ch])
                assert value&15 == tables[slot]['levels'][pos], (slot,pos,value)
                assert value>>4 == sim.u4(b.q,b.x,b.p,b.d,b.h,b=tone)>>4
                seen.add((ch,slot,pos))
                b.run(1)
    assert len(seen)==4*16*32
    print(len(seen),'R2 latch samples checked')


if __name__=='__main__':
    verify('--v3' in sys.argv)
