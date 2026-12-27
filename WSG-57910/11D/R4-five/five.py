"""R3c wiring, five active slots. Local candidate only. No USB or programmer I/O."""
import csv
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
R3C = HERE.parent / 'R3c'
CLOCK, FRAME, SIZE = 4_000_000, 210, 1 << 19
VOICES = range(5)
OPS = (5, 6, 1, 2, 3)
HASHES = {
    4: 'a9bf104cc75b3a49d619a79549d2b4eb12f37fa82df843ec61c0133f1e2ea20a',
    6: 'e417791d3e8ee04f64f8bca4c52998452b401a6ecd1be7ba87da4ac8ef79d75d',
    10: '2604be33450e6013b366c5846449c488843997d2516fb207bb3a14d19790bd6f',
    13: '29f320d7e4681fa41bdaac212262ac9b5470b34fe4fb993c6786dc3d430d19a7',
}


def reference():
    rom = {}
    for u, digest in HASHES.items():
        path = HERE.parent / 'R3/ROM-Inst16-v3' if u == 6 else R3C / 'ROM'
        image, = path.glob(f'U{u}_*.bin')
        rom[u] = image.read_bytes()
        assert len(rom[u]) == SIZE and sha256(rom[u]).hexdigest() == digest
    return rom


def pitch(note):
    return round(440 * 2**((note-69)/12) * FRAME * 2**20 / CLOCK)


def code(note):
    return note - (21 if note < 66 else 2)


def make_words():
    words = [-1] * 128
    for first, stop, digits in ((21, 66, range(3)), (66, 109, range(3, 5))):
        for note in range(first, stop):
            words[code(note)] = pitch(note)
        missing = {j: sorted(set(range(16)) - {pitch(k) >> (4*j) & 15
                                              for k in range(first, stop)}) for j in digits}
        for i in range(max(map(len, missing.values()))):
            index = code(stop - 1) + 1 + i
            assert index % 64 < 56
            words[index] = sum(v[i] << (4*j) for j, v in missing.items() if i < len(v))
    assert [i for i,k in enumerate(words) if k >= 0] == [*range(46), *range(64,119)]
    return words


def images(old, words):
    # D0..4 still encode 6*group + voice. Codes 30,31 must never alias CH0 or CH1.
    u10 = bytearray(old[10])
    u6 = bytearray(old[6])
    for a in range(SIZE):
        if (a >> 8 & 31) >= 30:
            u10[a] = old[10][(a & ~0x1f00) | (5 << 8)]  # target absent CH5
        if a >> 18:
            if (a & 3) >= 2:
                u10[a] = 104  # illegal bank-1 voice, recover to bank 0
            elif a & 0x1c083 == 0x8081:
                u10[a] &= 0x7c  # j5 END# low, CH4 -> CH0
        op = a >> 8 & 7
        if op in OPS:
            k = words[a >> 12]
            nibble = a >> 4 & 15 if k < 0 else k >> (4*OPS.index(op)) & 15
            u6[a] = (nibble << 4) | (old[6][a] & 15)
    return {6: bytes(u6), 10: bytes(u10)}


def startup(rom):
    # Follow all possible carries from arbitrary U3 data, with REQ and address low.
    q, x = divmod(np.arange(65536), 256)
    n = np.frombuffer(rom[10], np.uint8)
    z = np.frombuffer(rom[13], np.uint8)
    main = n[q | ((x & 3)<<14) | ((x & 48)<<12) | ((x & 128)<<11)].astype(int)
    az = ((x&12)<<6) | ((q&128)<<3) | ((x&3)<<11) | ((x&112)<<9) | ((q&16)<<12)
    assert not np.any(np.ptp((z & 43).reshape(-1, 256), axis=1))
    for bit in (9,15,17):
        assert np.all((z&47) == (z[np.arange(SIZE)^(1<<bit)]&47))
    nxt = ((main & 127) | ((z[az].astype(int) & 8)<<4))<<8
    nxt |= (main & 128) | ((q&32)>>1) | (z[az]&35)
    cy = (z.reshape(-1,256) & 4)
    lo, hi = cy.min(axis=1)[az>>8], cy.max(axis=1)[az>>8]
    ok = ((q & ~3) == 108) & ((q & 3) < (3 - (x>>7))) & ((x & 55) == 16)
    for t in range(600):
        if ok.all():
            break
        ok |= ok[nxt | lo] & ok[nxt | hi]
    assert ok.all()
    print('Idle startup: 65536 U9/U12 states, <=', t, 'ticks')


def audit_controller(rom):
    # Independently decode the R2 commands with five valid addresses. Do not
    # patch or read the six-channel U10 as the expected answer.
    ref, = (HERE.parent/'R2/ROM').glob('U10_*.bin')
    raw = ref.read_bytes()
    assert sha256(raw).hexdigest() == '557d5d39d7ea66c2195df89592ad1e21393c625c2c757b643b197699c6c49017'
    r2 = np.frombuffer(raw, np.uint8)
    a = np.arange(SIZE)
    c, bank = a & 3, a >> 18
    j = ((a >> 14 & 3) << 1) | (a >> 7 & 1)
    cmd, voice = divmod(a >> 8 & 31, 6)
    local = np.where((cmd < 5) & (voice < 5) & (voice//3 == bank), voice%3, 3)
    op = np.array([[5,6,0,1,2,7], [5,6,3,4,7,7]])[a >> 13 & 1,cmd]
    base = r2[(a & 0x3e0ff) | (op << 10) | (local << 8)]
    end = (j == 5) & ((a & 65536) == 0) & (c == 2-bank)
    expect = np.where(end, (base & 124) | ((1-bank) << 7), (base & 127) | (bank << 7))
    expect = np.where(j >= 6, 104 | (bank << 7), expect)
    expect = np.where(c >= 3-bank, 104, expect)
    assert np.array_equal(np.frombuffer(rom[10],np.uint8),expect)
    print('U10 vs independent R2 decode: 524288 addresses, CH2 -> CH3 and CH4 -> CH0')


def addr(c,j):
    return (c//3)*0x4000 + c%3 + 4*j


def verify(rom, old, words):
    audit_controller(rom)
    startup(rom)
    for a, byte in enumerate(rom[6]):
        op, k = a >> 8 & 7, words[a >> 12]
        if op in OPS:
            assert byte & 15 == ((a&15) + ((a>>4)&15) + ((a>>11)&1)) & 15
            assert byte >> 4 == (a>>4 & 15 if k < 0 else k >> (4*OPS.index(op)) & 15)
        else:
            assert byte == old[6][a]
    print('U6 all 524288 addresses checked, 88 piano notes, 5 complete digit alphabets')
    spec = spec_from_file_location('dip', HERE.parent / 'R3b/audit.py')
    dip = module_from_spec(spec)
    spec.loader.exec_module(dip)
    pins = json.loads((R3C/'pins.json').read_bytes())
    assert pins['U2-1'] == pins['U10-1'] == pins['U12-19'] == 'GROUP'
    dip.inputs = lambda rev: (pins, rom)

    class Five(dip.Bench):
        def tick(self, check=True):
            c, slot = divmod(self.t % FRAME,42)
            j,f = divmod(slot,7)
            assert self.sa(self.e) == addr(c,j)
            assert self.control(self.e) == (4 if f in (1,2) else 2 if f == 5 else 6)
            assert (self.enable(self.e) == 0) == (f >= 4)
            before = len(self.strobes)
            value = super().tick(False)  # parent timing assertions are six-slot only
            assert (len(self.strobes) > before) == (slot == 36)
            return value

        def word(self, c, shift=4):
            return sum((self.mem[addr(c,j)] >> shift & 15) << (4*j) for j in range(5))

    b = Five('R4')
    rng = Random(4205)
    b.mem[:] = rng.randbytes(32768)
    before = bytes(b.mem)
    for _ in range(100):
        phases = [b.word(c,0) for c in VOICES]
        pitches = [b.word(c) for c in VOICES]
        for _ in range(FRAME):
            b.hostset(rng.randrange(64),rng.randrange(64))
            b.tick()
        for c in VOICES:
            assert b.word(c,0) == (phases[c]+pitches[c]) % (1<<20)
            assert b.word(c) == pitches[c]
            assert b.strobes[-5+c][1] & 15 == before[addr(c,5)] & 15
    used = {addr(c,j) for c in VOICES for j in range(6)}
    assert len(used)==30 and all(b.mem[a] == before[a] for a in range(32768) if a not in used)
    assert [t for t,_ in b.strobes] == list(range(36,100*FRAME,42))
    print('3+2 bank order, 30 SRAM addresses, 500 phase and U5 slots every 42 ticks, 21000 random idle ticks')
    for cmd in (5,11,17,23,29,30,31):
        for msb in (0,32):
            b.hostset(cmd | msb | 64, 42)
            for _ in range(2*FRAME):
                b.tick()
                assert not b.e['ACK']
            assert [b.word(c) for c in VOICES] == pitches
            assert all(b.mem[addr(c,5)] == before[addr(c,5)] for c in VOICES)
    print('14 reserved addresses: no ACK and no pitch or tone update')
    b = Five('R4')
    expected = [0]*5
    worst = [0,0]
    for c in VOICES:
        for offset in range(FRAME):
            key = 21 + (offset*29 + c)%88
            v = code(key)
            d = 6 + c + ((v&64)>>1)
            b.hostset(d,v&63)
            for _ in range(5 + (offset-b.t-5)%FRAME):
                b.tick()
            assert b.t % FRAME == offset
            for req in (1,0):
                b.hostset(d | (req<<6),v&63)
                for latency in range(1,FRAME+1):
                    b.tick()
                    if b.e['ACK'] == req:
                        break
                else:
                    raise AssertionError((c,offset,req))
                worst[req] = max(worst[req],latency)
                assert b.t % FRAME == (42*(c+1))%FRAME
                if req:
                    for _ in range(offset%43):
                        b.tick()
            expected[c] = pitch(key)
            assert [b.word(i) for i in VOICES] == expected
    print('5 x 210 REQ offsets, 88 keys per channel, no other pitch change. ACK rise/fall max ticks:', *reversed(worst))
    for c in VOICES:
        for j in range(5):
            base = 64 if j >= 3 else 0
            for value in range(16):
                v = next(i for i in range(base,base+56) if words[i] >= 0 and words[i] >> (4*j) & 15 == value)
                b.tx(c,2+j%3,v)
                expected[c] = (expected[c] & ~(15 << (4*j))) | value << (4*j)
                assert [b.word(i) for i in VOICES] == expected
        b.tx(c,0,17*(c+1))
    for c in VOICES:
        for j in range(6):
            out = sum(b.tx(c,2+j%3,(56 if j<3 else 120)+k)<<k for k in range(0 if j==5 else 4,8))
            assert out == (17*(c+1) if j==5 else 240)
    print('400 digit writes, 5 distinct tones, 140 serial bits read; digital model only')
    for c in VOICES:
        for v in range(128):
            b.tx(c,1,v)
            if words[v] >= 0:
                expected[c] = words[v]
            assert [b.word(i) for i in VOICES] == expected
        for j,v in enumerate((25,3,18,85,64)):
            b.tx(c,2+j%3,v)
        expected[c] = 0
        assert [b.word(i) for i in VOICES] == expected
    print('5 x 128 OP6 codes incl. 118 and no-change holes, per-voice zero step by five digit writes OK')


def main():
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    old, words = reference(), make_words()
    with TemporaryDirectory(dir=HERE) as tmp:
        path = Path(tmp)
        rom, sums = dict(old), []
        for u, data in images(old,words).items():
            f = path / f'U{u}_R4_5CH_4MHz_Inst16v3_OFFLINE_SST39SF040.bin'
            f.write_bytes(data)
            rom[u] = f.read_bytes()
            assert rom[u] == data and len(data) == SIZE
            sums.append(f'{sha256(data).hexdigest()}  {f.name}')
        verify(rom,old,words)
        (path/'SHA256SUMS.txt').write_text('\n'.join(sums)+'\n',encoding='ascii')
        (path/'words.json').write_text(json.dumps(words)+'\n',encoding='ascii')
        with (path/'piano.csv').open('w',newline='',encoding='ascii') as f:
            writer=csv.writer(f)
            writer.writerow(('MIDI','code','step_hex','actual_Hz'))
            for key in range(21,109):
                writer.writerow((key,code(key),f'{pitch(key):05X}',f'{pitch(key)*CLOCK/FRAME/(1<<20):.6f}'))
        out=HERE/'candidate'
        out.mkdir(exist_ok=True)
        for f in path.iterdir():
            f.replace(out/f.name)
        print(*sums,sep='\n')


if __name__ == '__main__':
    main()
