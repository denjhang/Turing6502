"""Offline only. Check the R2 scan while the host is late releasing REQ."""
import json
import sys
from hashlib import sha256
from pathlib import Path

R2 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R2.parents[2] / "docs/s11a"))
import test_small_patch as sim
from pitch_order import plan


def image(folder, chip):
    for line in (folder / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split()
        if name.startswith(f"U{chip}_"):
            data = (folder / name).read_bytes()
            assert len(data) == 524288 and sha256(data).hexdigest() == digest
            return data
    raise ValueError(chip)


def load_roms():
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    v3 = R2 / "YM2163/Inst16_v3"
    wave = image(v3, 4)
    tables = json.loads((v3 / "waves.json").read_text())
    # Model.step asserts the legacy 8-wave sample. The control path sees
    # only U4 bit 4, identical in both images. Check v3 samples separately.
    standard = image(R2 / "ROM", 4)
    assert all((a ^ b) & 16 == 0 for a, b in zip(standard, wave))
    actual_u4 = sim.compile_rom(4, wave.__getitem__)
    for chip in (6, 10, 13):
        chip_data = image(R2 / "ROM", chip)
        setattr(sim, f"u{chip}", sim.compile_rom(chip, chip_data.__getitem__))
    return actual_u4, tables


def fixed_write(b, ch, op, value, setup, high, low):
    # Drive the pins on a fixed schedule. Never branch on the ACK signal
    # during the transfer. Only the test observer checks the resulting state.
    b.d = ch | (op << 2) | ((value & 64) >> 1)
    b.h = value & 63
    b.run(setup)
    b.d |= 64
    b.run(high)
    b.d &= ~64
    b.run(low)


def check_timed():
    # A one-tick deficit on either phase must fail at some offsets.
    for high, low, expected in [(167, 168, 4), (168, 167, 4), (168, 168, 0), (256, 256, 0)]:
        misses = busy = 0
        for ch in range(4):
            for phase in range(168):
                b = sim.Model()
                b.d = ch ^ 1
                b.run(phase)
                expected_tone = b.tone.copy()
                expected_tone[ch] = 37
                fixed_write(b, ch, 5, 37, 8, high, low)
                misses += b.tone != expected_tone
                busy += bool(b.x & 32)
        assert (misses, busy) == (expected if high < 168 else 0, expected if low < 168 else 0)
        print(f"672 offsets at high/low {high}/{low}: missed={misses}, still busy={busy}")
    # Same-host batch. Cover a full word, five digit writes, changing the
    # target voice and the data high bit. The model checks every SRAM write.
    for phase in range(168):
        b = sim.Model()
        b.run(phase)
        start = b.t
        for ch in (0, 3, 1, 2):
            fixed_write(b, ch, 6, 69 + ch, 8, 256, 256)
            assert b.k[ch] == sim.K[69 + ch]
            target = (0xfedcb - ch * 0x13579) & sim.mask
            for j in range(5):
                fixed_write(b, ch, j, sim.DIGIT_CODES[j][(target >> (j*4)) & 15], 8, 256, 256)
            fixed_write(b, ch, 5, 127 - 29*ch, 8, 256, 256)
            assert b.k[ch] == target and b.tone[ch] == 127 - 29*ch and not b.x & 32
        assert b.t - start == 28 * 520
    print("168 fixed batches x 28 commands passed (no host ACK reads)")


def check():
    actual_u4, tables = load_roms()
    b = sim.Model()
    for ch in range(4):
        b.send(ch, 5, 15)
        # Negative K selects the piano bank. Keep the four counters distinct.
        for op, code in plan(b.k[ch], (-11003 - 2903 * ch) & sim.mask):
            b.send(ch, op, code)
    b.run((-b.t) % 168)
    phase = b.phase.copy()
    start, edges = b.t, b.edges
    b.d, b.h = 5 << 2, 15
    b.run(7)
    b.d |= 64
    b.run(35)
    assert b.x & 32
    # Simulate the host stalling 47 ms after ACK high. Check the actual
    # latched wave samples as well as the default model's per-tick checks.
    until = b.t + 188000
    while b.t < until:
        b.run(min((36 - b.t) % 42, until - b.t))
        if b.t >= until:
            break
        ch = (b.t // 42) % 4
        old = (b.phase[ch] - b.k[ch]) & sim.mask
        w = actual_u4(b.q, b.x, b.p, b.d, b.h, b=b.mem[20 + ch])
        assert w & 15 == tables[8]["levels"][-(old >> 15) % 32]
        assert b.x & 32
        b.run(1)
    b.d &= ~64
    b.run((42 - b.t) % 168)
    assert not b.x & 32
    b.run((-b.t) % 168)
    ticks = b.t - start
    assert ticks % 168 == 0 and b.edges - edges == ticks // 42
    assert b.phase == [(p + (ticks // 168) * k) & sim.mask for p, k in zip(phase, b.k)]
    assert b.tone == [15] * 4
    print(f"47 ms held REQ: {ticks} ticks, {ticks // 168} frames, {b.edges - edges} latch edges")
    check_timed()


if __name__ == "__main__":
    check()
