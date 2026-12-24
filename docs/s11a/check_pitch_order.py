"""Check pitch updates against the pin-level model, without touching the board."""
import random

from pitch_order import digits, plan
from small_patch import FS, K
from test_small_patch import Model


def trace(old, commands):
    values = []
    for op, code in commands:
        assert 0 <= code < 120
        if op == 6:
            old = K[code]
        else:
            assert 0 <= op < 5
            mask = 15 << (4*op)
            old = (old & ~mask) | (K[code] & mask)
        values.append(old)
    return values


def baseline(old, target):
    result = []
    for j in digits(old, target):
        mask = 15 << (4*j)
        old = (old & ~mask) | (target & mask)
        result.append(old)
    return result


def compare():
    rng = random.Random(417)
    pairs = [(k-1, k) for k in range(16, 1 << 20, 16)]
    pairs += [(b, a) for a, b in pairs]
    pairs += [(rng.randrange(1 << 20), rng.randrange(1 << 20)) for _ in range(4096)]
    better = 0
    for old, target in pairs:
        low = baseline(old, target)
        new = trace(old, plan(old, target))
        assert (new or [old])[-1] == target and len(new) <= len(low)
        before, after = [max((abs(k-target) for k in seq), default=0)
                         for seq in (low, new)]
        assert after <= before
        better += after < before
    print('pairs, strictly lower peak error:', len(pairs), better)
    for a, b in [(0x4bb2,0x4bde),(65535,65536),(65536,65535),
                 (65520,65552),(131072,131071)]:
        seq = trace(a, plan(a,b))
        print(f'{a:05X} -> {b:05X}', [f'{x:05X}' for x in seq],
              'peak deviation Hz', max(abs(x-b) for x in seq)*FS/2**20)


def verify():
    m = Model()
    for c in range(4):
        m.send(c,5,0)
        for op, v in plan(None, 0x54321):
            m.send(c,op,v)
        assert m.field(c,4) == 0x54321
        m.send(c,5,15+16*c)
    tone = m.tone.copy()
    for c in range(4):
        for target in [*K,0x4bb2,0x4bde,0xffff,0x10000,0xffff,0xfff0,0x10010,
                       0x20000,0x1ffff,0xfffff,0,1]:
            old = m.k.copy()
            commands = plan(old[c],target)
            for (op,v), step in zip(commands, trace(old[c],commands), strict=True):
                delay = 4000 if target in (0x10010,0x1ffff) else 0
                m.send(c,op,v,offset=m.t%168,delay=delay)
                old[c] = step
                assert m.k == old and m.tone == tone and m.field(c,4) == step
            assert m.k[c] == target and not plan(target,target)
    print('pin model ticks, output edges:',m.t,m.edges)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    compare()
    verify()
