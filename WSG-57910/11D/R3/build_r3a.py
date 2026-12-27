"""WSG 018 R3a candidate. Two U4 input changes. No FTDI/programmer access."""
from hashlib import sha256
import json
from build_rom import HERE, model, V3, U4_SHA, U13_SHA, OUT

DEST = HERE / 'R3a-candidate'


class Registered(model.Study):
    def group_inputs(self, q, x, n):
        # U4 A15..18: STEP1, END#, GROUP, A2. P15 is still A11.
        return ((q & 2) << 14) | ((x & 16) << 12) | ((x & 128) << 10) | ((q & 128) << 11)

    def modified_ext(self, a):
        out = model.r.ext(a)
        idx = (a >> 10) & 7
        # At digit 5 f1->f2 U5 captures the wave using the original P15.
        # CLK is high at f2, so set P15 at f2->f3 and hold through f6.
        # The old U13 logic clears it on the slot boundary.
        if idx == 5 and (a & 8192) and (a & 65536):
            out |= 8
        return out


def build():
    if not __debug__:
        raise RuntimeError('Assertions required')
    model.INST = next(V3.glob('U4*.bin')).read_bytes()
    assert sha256(model.INST).hexdigest() == U4_SHA
    model.WAVES = json.loads((V3/'waves.json').read_text(encoding='utf8'))
    m = Registered(20)
    assert m.frame == 252 and m.period == 42
    for chip, rom in zip([4,6,10], m.images):
        assert rom == next(OUT.glob(f'U{chip}_*.bin')).read_bytes()
    orig13 = next((model.ROOT/'ROM').glob('U13_*.bin')).read_bytes()
    assert sha256(orig13).hexdigest() == U13_SHA and orig13 == m.u13
    m.u13 = bytes(map(m.modified_ext, range(524288)))
    assert all((a ^ b) in (0,8) for a,b in zip(orig13,m.u13,strict=True))
    pins = json.loads((HERE/'pins.json').read_text(encoding='utf8'))
    assert pins == model.pins and pins['U4-2']=='N1' and pins['U4-1']=='GND'
    assert pins['U12-12']==pins['U13-28']==pins['U10-2']=='END#'
    assert pins['U9-19']==pins['U10-5']==pins['U13-23']==pins['U2-8']=='A2'
    assert pins['U10-14']==pins['U9-4']=='N1'
    assert pins['U4-25']==pins['U12-9']==pins['U13-26']=='P15'
    pins.update({'U4-2':'END#','U4-1':'A2'})
    wave = bytearray(m.u4)
    for a, old in enumerate(wave):
        # STEP1 & !END# & A2 & P15. Odd digits 1 & 3 see P15=0 at
        # f6, digit 4 still has real P15 but A2=0. Only digit 5 qualifies.
        toggle = (a & 0x58800) == 0x48800
        wave[a] = (old & 31) | ((((a >> 17) & 1) ^ toggle) << 5)
    m.u4 = bytes(wave)
    assert all((a^b) in (0,32) for a,b in zip(m.u4,m.images[0],strict=True))
    # Exercise actual file bytes before exposing output files for programming.
    import tempfile
    DEST.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DEST) as tmp:
        from pathlib import Path
        paths = []
        for chip, data in [(4,m.u4),(13,m.u13)]:
            path = Path(tmp)/f'U{chip}_WSG018_R3a_6CH_4M_Inst16v3_SST39SF040.bin'
            path.write_bytes(data)
            assert len(data)==524288 and path.read_bytes()==data
            paths.append(path)
        m.u4,m.u13 = [p.read_bytes() for p in paths]
        m.test()
        assert [u for u,orig,new in zip((4,6,10,13),m.images,
                (m.u4,m.u6,m.u10,m.u13)) if orig != new] == [4,13]
        print('Changed ROMs vs installed R3: U4, U13')
        # Flip only the old N1 branch at U4, leaving U9 correct. This
        # models a stale input to the second ROM, NOT a fault in U9 itself.
        bad = [0,0]
        m.d = 0
        for _ in range(m.frame):
            q,x = m.q,m.x
            n=m.u10[q|((x&3)<<14)|((x&48)<<12)|((x&128)<<11)]
            addr = (x&8)<<8
            old = m.images[0]
            ref = old[addr | model.Study.group_inputs(m,q,x,n)] >> 5
            assert ref == m.u4[addr | m.group_inputs(q,x,n)] >> 5
            bad[0] += (old[addr | model.Study.group_inputs(m,q,x,n^2)] >> 5) != ref
            bad[1] += (m.u4[addr | m.group_inputs(q,x,n^2)] >> 5) != ref
            m.step()
        assert bad == [84,0],bad
        print('Isolated U4 N1 input inversion, affected ticks R3/R3a:',bad)
        # Check the group truth table for all U9/U12 output combinations.
        for q in range(256):
            for x in range(256):
                a = m.group_inputs(q,x,0) | ((x&8)<<8)
                actual = m.u4[a] >> 5
                expected = (x>>7) ^ bool(q&2 and q&128 and x&8 and not x&16)
                assert actual == expected
        manifest = ''
        for p in paths:
            dest = DEST/p.name
            p.replace(dest)
            manifest += f'{sha256(dest.read_bytes()).hexdigest()}  {dest.name}\n'
        (DEST/'SHA256SUMS.txt').write_text(manifest,encoding='ascii')
        (DEST/'candidate-pins.json').write_text(json.dumps(pins,indent=2)+'\n',encoding='utf8')
        print(manifest)


if __name__=='__main__':
    build()
