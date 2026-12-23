"""Carry test.2: static control levels for every binary U6/U4 reset state."""
from pathlib import Path
from collections import Counter
rom = (Path(__file__).resolve().parents[1]/'eda/Carry/ROM/U5_SEQ.bin').read_bytes()
assert len(rom) == 524288
cycle = [16*p+s for s in range(16) for p in (6,7,15,9,13,14)]
def tick(q, rst_n):
    return rom[q + 256*rst_n]
def flags(q):
    # 62256 CE# permanently low. Ignore output transitions and propagation time.
    oe, we, drive = (bool(q & mask) for mask in (128,64,32))
    return (not oe and we and not drive, not we, not we and drive)
for i,q in enumerate(cycle):
    assert tick(q,1)==cycle[(i+1)%96]
    clash,write,floating=flags(q)
    assert not clash and not floating and write==(q>>4==9)
counts=Counter()
for q in range(256):
    assert tick(q,0)==239
    if q not in cycle: assert tick(q,1)==239
    for name,flag in zip(('dual_output','write_selected','write_without_U9'),flags(q)):
        counts[name]+=int(flag)
    # External reset held low. U4's current reset output may still be high.
    for old in (0,1):
        first=tick(q,old)
        second=tick(first,0)
        assert second==239 and tick(second,1)==96
        assert not flags(first)[0]
        counts['write_at_first_edge']+=int(flags(first)[1])
print('256 U6 start codes:',dict(counts))
print('512 start combinations: EF by second rising edge under reset, 60 on first sequencer edge seeing reset released.')
print('96 normal states: no static contention, write only in phase 9. Counts are combinations, not probabilities.')
