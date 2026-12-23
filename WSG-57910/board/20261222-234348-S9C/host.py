"""S9C only. No USB until --s9c-location is explicitly given."""
import argparse
from time import sleep

BLOCK = 128
READ, WRITE, LOOP, WB = 8, 16, 24, 32


def d(v):
    return bytes((0x80, v, 0xbf))*24  # D6 always input


def c(v=None):
    return bytes((0x82, v or 0, 0 if v is None else 255))*24


SAFE = d(BLOCK) + c()


def put(a, v):
    assert 0 <= a < 8 and 0 <= v < 256
    r = WRITE | a
    # Configure address and WE# with both devices blocked. CS# pulse writes.
    return d(BLOCK | r) + c(v) + d(r) + d(BLOCK | r) + c() + d(BLOCK)


def get(a):
    assert 0 <= a < 8
    r = READ | a
    return c() + d(BLOCK) + d(BLOCK | r) + d(r) + b'\x83' + d(BLOCK | r) + d(BLOCK)


def start(wb):
    r = READ | (WB if wb else 0)
    return SAFE + d(BLOCK | r) + d(r) + d(r | 16)


def stop(wb):
    # >2 ms at 60 MHz command clock. Wait for Q=28h before releasing CS#.
    r = READ | (WB if wb else 0)
    return d(r)*2048 + d(BLOCK | r) + SAFE


def check(before, after, wb):
    assert len(before) == len(after) == 8
    n = (after[1]-before[1]) % 32 if wb else 0
    want = bytes([(x & 224) | ((x+k*n) & 31)
                  for x,k in zip(before[:4], (4,1,2,3))]) + before[4:]
    if after != want:
        raise ValueError(f'expected {want.hex()} actual {after.hex()}')
    return n


def bench(tx, audio):
    snapshot = b''.join(get(i) for i in range(8))
    def init(vals):
        for i in (4,5,6,7,0,1,2,3):
            tx(put(i, vals[i]))
        got = tx(snapshot, 8)
        if got != vals:
            raise IOError(f'init {vals.hex()} read {got.hex()}')
        print('8-byte readback', got.hex(), flush=True)
    seed = bytes([28,61,94,127,0,0,0,0])
    init(seed)
    seen = set()
    for wb, delays in [(False,[.018]), (True,[.0113,.0167,.0231,.0319,.0477])]:
        for delay in delays:
            tx(start(wb) + b'\x81',1)
            try:
                sleep(delay)  # No USB stream during this interval
            finally:
                tx(stop(wb) + b'\x81',1)
            got = tx(snapshot,8)
            n = check(seed, got, wb)
            print('WB', int(wb), got.hex(), 'frames mod 32', n, flush=True)
            if wb:
                seen.add(n)
            seed = got
    if not seen - {0}:
        raise RuntimeError('no observed advance; inconclusive')
    if audio:
        init(seed[:4]+bytes([0,1,1,0]))
        try:
            tx(start(True)+b'\x81',1)
            sleep(.45)
        finally:
            tx(stop(True)+b'\x81',1)
            init(seed)
            tx(start(False)+b'\x81',1)
            sleep(.005)
            tx(stop(False)+b'\x81',1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--s9c-location',type=int,required=True)
    p.add_argument('--audio',action='store_true')
    args = p.parse_args()
    import ftd2xx as ft
    ports = [ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    hits = [o for o in ports if o['type']==8 and o['id']==0x04036014
            and o['location']==args.s9c_location and not o['flags']&1]
    if len(hits)!=1:
        p.error('expected one idle FT232H at requested location')
    dev = ft.open(hits[0]['index'])
    def tx(b,n=0):
        b += b'\x87'
        if dev.write(b)!=len(b):
            raise IOError('short write')
        data = dev.read(n) if n else b''
        if len(data)!=n:
            raise IOError('short read')
        return data
    try:
        dev.setTimeouts(2500,2500)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        sleep(.05)
        dev.purge()
        if tx(SAFE+b'\xaa',2)!=b'\xfa\xaa':
            raise IOError('sync')
        try:
            bench(tx,args.audio)
        finally:
            tx(SAFE+b'\x81',1)
    finally:
        dev.close()


if __name__ == '__main__':
    main()
