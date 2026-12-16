"""One 19-in / 8-out lookup table, external registers, four reads per sample.
Software model only. No FTDI, chip programmer or third-party ROM required.
"""
from pathlib import Path
import argparse
import hashlib
import math
import random
import wave

RATE = 32000
NAMES = ("sine", "triangle", "saw", "pulse50", "pulse25", "pulse12", "organ", "fold")


def level(page, index):
    t = index / 256
    a = math.tau * t
    x = (math.sin(a), 1 - 4 * abs(t - .5), 2 * t - 1,
         1 if t < .5 else -1, 1 if t < .25 else -1, 1 if t < .125 else -1,
         .65 * math.sin(a) + .35 * math.sin(2 * a), math.sin(2 * a))[page]
    return round(3.5 + 3.5*x)


def make_table():
    rom = bytearray(1 << 19)
    for addr in range(len(rom)):
        x, k, carry = addr & 15, addr >> 4 & 15, addr >> 8 & 1
        part, page, prev = addr >> 9 & 3, addr >> 11 & 7, addr >> 14 & 15
        # A18 selects active output. Code 4 is the digital rest level.
        code = level(page, x*16 + prev) if part == 3 and addr >> 18 else 4
        rom[addr] = (code << 5) | (x + k + (carry if part else 0))
    return rom


def tick(rom, phase, step, page, gate=True):
    value = carry = 0
    for part in range(4):
        shift = 4 * part
        prev = (phase >> (shift-4)) & 15 if part else 0
        addr = ((phase >> shift & 15) | ((step >> shift & 15) << 4) | carry << 8
                | part << 9 | page << 11 | prev << 14 | int(gate) << 18)
        out = rom[addr]
        value |= (out & 15) << shift
        carry = (out >> 4) & 1
    return value, out >> 5


def verify(rom):
    # Independent 16-bit addition, wrapping and waveform address checks.
    rng = random.Random(6502)
    for page in range(8):
        for index in range(256):
            for low, step in [(255, 1), (0, 65535), (rng.randrange(256), rng.randrange(65536))]:
                phase = index*256 + low
                for gate in (False, True):
                    got = tick(rom, phase, step, page, gate)
                    expected = ((phase+step) % 65536, level(page, index) if gate else 4)
                    if got != expected:
                        raise ValueError((phase, step, page, gate, got, expected))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("out"))
    out = parser.parse_args().out
    out.mkdir(exist_ok=True, parents=True)
    rom = make_table()
    verify(rom)
    (out / "demo.bin").write_bytes(rom)
    audio = bytearray()
    phase = 0
    for page, name in enumerate(NAMES):
        # Remove DC in the listening copy only. This is not an analog DAC model.
        dc = sum(level(page, i) for i in range(256)) / 256
        for freq in (440, 554.365, 659.255, 880):
            step = round(freq*65536/RATE)
            for i in range(RATE//4):
                phase, code = tick(rom, phase, step, page)
                fade = min(i, RATE//4-1-i, 128)/128
                audio.append(128 + round((code-dc)*16*fade))
        print(f"{page} s  {name}")
    with wave.open(str(out / "demo.wav"), "wb") as f:
        f.setparams((1, 1, RATE, 0, "NONE", "NONE"))
        f.writeframes(audio)
    print("PASS 12288 vectors,", len(rom), "bytes, SHA256", hashlib.sha256(rom).hexdigest())


if __name__ == "__main__":
    main()
