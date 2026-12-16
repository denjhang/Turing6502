"""Check phase RAM, inter-voice carry isolation and 1M addresses against wide sums.
Run after test_wsg10.py. Uses only local files, no USB device.
"""
from pathlib import Path
from random import Random
import hashlib

BASE = Path(__file__).resolve().parent
VOICES = ((0, 5), (6, 4), (11, 4))


def images():
    u6, u7 = ((BASE/'flash'/name).read_bytes()
              for name in ('U6_write.bin', 'U7_voice.bin'))
    if len(u6) != 524288 or len(u7) != 524288:
        raise ValueError('Wrong image size')
    wave = bytes(int(v, 16) for v in (BASE/'build/1m.hex').read_text('ascii').split())
    if hashlib.sha256(wave).hexdigest() != '8e723ad91e46ef1a186b2ed3c99a8bf1c571786bc7ceae2b367cbfc80857a394':
        raise ValueError('Wrong 1M reference')
    return u6, u7, wave


def reference(ram, wave):
    # Each wide phase wraps independently. Top five bits select the sample.
    result = bytearray(ram)
    samples = []
    for start, n in VOICES:
        phase = delta = 0
        for x in reversed(ram[start:start+n]):
            phase = phase*16 + (x & 15)
            delta = delta*16 + (x >> 4)
        phase = (phase+delta) % (16**n)
        for j in range(n):
            result[start+j] = (ram[start+j] & 240) + ((phase >> (4*j)) & 15)
        ctl = ram[start+n]
        addr = 32*(ctl & 7) + (phase >> (4*n-5))
        samples.append((addr, wave[addr]*(ctl >> 4), ctl >> 4))
    return bytes(result), samples


def lookup(ram, acc, u6, u7):
    # Same bit routing as U6, U7 and U8 in rtl/wsg10.sv, no host command.
    result, samples = bytearray(), []
    for slot, value in enumerate(ram):
        low = value | ((acc & 16) << 10)
        addr6 = (slot << 15) | low
        point = ((acc & 15) << 1) | (acc >> 5)
        addr7 = (slot << 14) | ((acc & 16) << 9) | (point << 8) | value
        word = u7[addr7]
        if slot in (5,10,15):
            samples.append(((value & 7)*32 + point, word, value >> 4))
        result.append(u6[addr6])
        acc = ((acc & 8) << 2) | (word & 31)
    return (bytes(result), samples), acc


def main():
    u6, u7, wave = images()
    host=(BASE/'flash/U2_host.bin').read_bytes()
    assert len(host)==524288
    for a,b in enumerate(host):
        if (b>>7)!=int(((a>>13)&15) not in (5,10,15)): raise AssertionError(a)
    for slot in (5,10,15):
        for v in range(16384):
            addr=(v&7)*32+((v>>8)&31)
            if u7[(slot<<14)|v]!=wave[addr]*((v>>4)&15): raise AssertionError((slot,v))
    print('PASS 49152 DAC addresses and 524288 enable checks')
    cases = 0
    for start, n in VOICES:
        for slot in range(start, start+n):
            for cin in (0, 1):
                for value in range(256):
                    total = (value & 15) + (value >> 4) + (cin if slot != start else 0)
                    write = u6[slot << 15 | cin << 14 | value]
                    if write != (value & 240) + total % 16:
                        raise AssertionError(('write', slot, cin, value))
                    for point in range(32):
                        word = u7[slot << 14 | cin << 13 | point << 8 | value]
                        if word != 32 + total:
                            raise AssertionError(('carry', slot, cin, value, point))
                        cases += 1
    rng = Random(6502)
    vectors = [bytes([x])*16 for x in (0, 15, 16, 31, 127, 240, 254, 255)]
    vectors += [rng.randbytes(16) for _ in range(4096)]
    visited = [set() for _ in VOICES]
    for i, ram in enumerate(vectors):
        acc = i % 64
        for frame in range(3):
            actual, acc = lookup(ram, acc, u6, u7)
            expected = reference(ram, wave)
            if actual != expected:
                raise AssertionError((i, frame, ram.hex(), expected, actual))
            ram = actual[0]
            for seen, (addr, _, _) in zip(visited, actual[1]):
                seen.add(addr)
    if any(len(seen) != 256 for seen in visited):
        raise AssertionError('Incomplete ROM address coverage')
    bad = bytearray(u6)
    bad[0] ^= 1
    if lookup(bytes(16), 0, bad, u7)[0] == reference(bytes(16), wave):
        raise AssertionError('Missed corrupt U6')
    print(f'PASS arithmetic={cases} frames={3*len(vectors)} addresses={[len(s) for s in visited]} U6 fault detected')


if __name__ == '__main__':
    main()
