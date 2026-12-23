"""S9C, 4 MHz. U9's eight actual output levels ARE the sequencer state."""
from pathlib import Path
import hashlib

DIR = Path(__file__).resolve().parent
BIN = DIR / 'U10_S9C_SST39SF040.bin'


def cycle(wb):
    # Q7..0 = A2 OE# WE# CLK ADD# STEP2 STEP1 STEP0.
    # STEP2 clocks U5 on the rising edge. Only channel 0 keeps bit 2
    # high during addition. CLK falls at write release, giving a distinct
    # state from the setup interval while preserving RAM address and data.
    states = []
    for ch in range(4):
        k = ch or 4
        states.extend(x | ch for x in (0x68, 0x28, 0x38, 0x78, 0xf8,
                                      0xb8, 0xbc, 0xfc, 0x7c))
        states.append(0x70 | k)
        if wb:
            states.append(0x50 | k)
        states.append(0x60 | k)
    assert len(set(states)) == len(states)
    return dict(zip(states, states[1:] + states[:1]))


def compile_rom():
    data = bytearray()
    for bank in range(64):
        seq = cycle(bool(bank & 32))
        addr, mode = bank & 7, bank >> 3 & 3
        selected = (addr & 3) | ((addr & 4) << 5)
        for q in range(256):
            if mode == 3:
                val = seq.get(q, 0x68)
            elif mode == 1 and not addr:
                # Read address zero doubles as a boundary stop. Switch just
                # M1 between read zero and cycle. CLK is the only changing
                # next-state bit at the release point.
                val = 0x28 if q == 0x28 else seq.get(q, 0x68)
            else:
                val = (0x68, 0x28, 0x48)[mode] | selected
            data.append(val)
    return bytes(data) * 32  # A14..A18 wired low. Mirror all 16 KiB banks.


if __name__ == '__main__':
    image = compile_rom()
    assert len(image) == 524288
    BIN.write_bytes(image)
    digest = hashlib.sha256(image).hexdigest()
    (DIR / 'SHA256SUMS.txt').write_text(f'{digest}  {BIN.name}\n', encoding='ascii')
    print(digest, BIN.name)
