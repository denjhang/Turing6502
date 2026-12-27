"""Compare two failed bench patterns in the local DIP model. No USB access.

Fix only one receiver at a time. Neither a floating pin nor an unknown SRAM
power-up state can be inferred from a match. This is a continuity checklist aid.
"""
from concurrent.futures import ProcessPoolExecutor
from functools import cache
import json

from verify import HERE, R3, KEEP6, load, pin_model


@cache
def model():
    pins = json.loads((HERE / 'pins.json').read_bytes())
    rom = {u: load(HERE / 'ROM', u) for u in (4, 10, 13)}
    rom[6] = load(R3 / 'ROM-Inst16-v3', 6, KEEP6)
    return pin_model({'R3c': (pins, rom)})


def run(rev, fault, initial):
    b = model().Bench(rev, fault)
    b.mem[:] = bytes([initial]) * len(b.mem)
    channels = range(6)

    def tx(c, group, val):
        return b.tx(c, group, val, check=False)

    def read(c, j, bits):
        return sum(tx(c, 2 + j % 3, (56 if j < 3 else 120) + k) << k for k in bits)

    def clear():
        for c in channels:
            tx(c, 0, 0)
        for c in channels:
            for j, v in enumerate((3, 6, 15, 82, 64)):
                tx(c, 2 + j % 3, v)

    try:
        if rev == 'R3a':
            # First six writes of the original probe, one read per voice.
            for c in channels:
                tx(c, 0, 0)
            for c, key in enumerate((48, 54, 60, 67, 71, 77)):
                tx(c, 0, (c + 1) << 4)
                tx(c, 1, key - (21 if key < 66 else 2))
            words = []
            for c in channels:
                pitch = sum((read(c, j, range(4, 8)) >> 4) << (4*j) for j in range(5))
                words.extend((pitch, read(c, 5, range(8))))
            return 'zero:%d/12' % words.count(0)
        clear()
        got, stored = [], []
        for val in (0, 32, 64, 16, 0):
            for c in channels:
                tx(c, 0, val)
            if val:
                stored.extend(b.mem[16384*(c//3)+20+c%3] == val for c in channels)
            for _ in range(2):
                for c in channels:
                    value = read(c, 5, range(8))
                    if fault is None:
                        assert value == val
                    got.append(value)
        clear()
        return 'zero:%d/60 stored:%d/18' % (got.count(0), sum(stored))
    except TimeoutError:
        return 'ACK-timeout'


def compare(fault):
    return ' '.join([str(fault), run('R3a', fault, 0), run('R3c', fault, 0),
                     run('R3c', fault, 0x5a)])


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    print('Single forced receiver | R3a first set (00) | R3c (00) | R3c (5A)')
    print('Initial SRAM in parentheses. Undriven data bus reads as 00 in all cases.')
    cases = [None, ('U13-28', 0), ('U13-2', 1), ('U6-25', 1), ('U2-27', 1),
             ('U10-28', 0), ('U10-5', 0), ('U6-23', 0), ('U2-20', 1),
             ('U6-24', 1), ('U2-22', 1), ('U6-22', 1), ('U4-2', 0), ('U4-1', 0)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for result in pool.map(compare, cases):
            print(result, flush=True)
