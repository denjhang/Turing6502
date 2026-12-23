"""FT232H MPSSE timer for S11A only. D0 is U10 H0; never clock in write mode."""
import host as h
from pathlib import Path
import struct
rom=Path(__file__).resolve().parents[3]/'11A'/'ROM'/'U10_S11A_SST39SF040.bin'
def check_rom():
    r=rom.read_bytes()
    assert len(r)==524288
    for t in range(8):
        for a in (24,8):
            k=(t<<16)|(a<<8)
            if t or a==24:assert r[k:k+256]==r[k+256:k+512]
            else:assert set(r[k:k+256])=={0x28} and set(r[k+256:k+512])=={0x29}
# divide-by-5 enabled; adaptive and three phase off. clock-only 120 kHz.
setup=b'\x8b\x97\x8d\x86\x31\x00'
def wait(n):
    assert 0<n<=65536
    return b'\x8f'+struct.pack('<H',n-1)
def d(x):return bytes((128,x,255))*2
def c(x=None):return bytes((130,x or 0,0 if x is None else 255))*2
def begin():return d(8)+wait(1)+d(8)+d(136)+d(128)
def put(i,v):
    a=h.address(i)|16
    return d(a|128)+c(v)+d(a)+d(a|128)
def finish():return c()+d(128)+d(136)+d(8)+d(24)
def reset(tx):
    tx(h.stop(True),1)
    tx(h.SAFE+b''.join(h.put(i,0) for i in range(32)))
    assert tx(snap,32)==bytes(32)
    tx(h.start(False),1)
    import time
    time.sleep(.006)
    tx(h.stop(False),1)
    assert tx(snap,32)==bytes(32)
snap=b''.join(h.get(i) for i in range(32))
