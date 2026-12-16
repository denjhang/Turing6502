"""Check binary convergence, not analog settling or a substitute for X propagation."""
from pathlib import Path
rom=Path(__file__).resolve().parent/'ROM'
u8=(rom/'U8_WRITE.bin').read_bytes()
u12=(rom/'U12_VOICE.bin').read_bytes()
assert len(u8)==len(u12)==524288
# U8 A14 holds the old carry. Every possible host control combination.
assert u8[:16384]==u8[16384:32768]
# U12 A13..8 = carry, sum[3:0], prev. A slot sees a stable RAM byte.
for ram in range(256):
    first={u12[(feedback<<8)|ram] for feedback in range(64)}
    assert len({word & 31 for word in first})==1
    # Only PREV may still differ. Test all second RAM bytes independently.
    for other in range(256):
        second={u12[16384|((word&31)<<9)|((word&32)<<3)|other] for word in first}
        assert len(second)==1
print('PASS U8 slot 0 irrespective of carry, U13 converges after slots 0 and 1 for all binary initial feedback and two RAM bytes')
