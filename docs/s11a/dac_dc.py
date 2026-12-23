"""Old WSG 017 S11A only. Offline unless --s11a-location is supplied.
Overwrites the test SRAM. No audio playback or ROM programming.
"""
from pathlib import Path
import sys
import time

BASE = Path(__file__).resolve().parents[2] / "WSG-57910" / "11A"
sys.path.insert(0, str(BASE))
import host as h


def cases():
    # Wave 2 is the ramp. Its two P15 entries agree for every high nibble.
    image = (BASE / "ROM" / "U4_S11A_SST39SF040.bin").read_bytes()
    for p15 in (0, 1):
        addr = (p15 << 11) | (2 << 8)
        if image[addr:addr + 16] != bytes(range(16)):
            raise ValueError("Unexpected S11A U4 image")
    for w in (0, 15, 1, 2, 3, 4, 8, 0):
        yield w, 1
    # Small offset from midpoint keeps the output amp away from the rails.
    for v in (0, 1, 2, 4, 8, 15):
        yield 9, v


def describe(w, v):
    pins = " ".join(str(p) for bit, p in enumerate((12, 15, 16, 19)) if w & (1 << bit))
    return (f"W={w:2} V={v:2} | U5 HIGH (wave only) [{pins or '-'}] | "
            f"U8-3 / U8-1 ideal {5*w/16:.4f} V")


def run(tx, *_):
    tests = list(cases())
    snap = b"".join(h.get(i) for i in range(32))

    def check(data, stage):
        got = tx(snap, 32)
        if got != data:
            raise IOError(f"{stage} mismatch, discard reading. Expected {data.hex()} got {got.hex()}")

    def hold(data):
        tx(h.stop(False), 1)
        tx(h.SAFE + b"".join(h.put(i, x) for i, x in enumerate(data)))
        check(data, "init")
        tx(h.start(False), 1)
        time.sleep(.01)
        tx(h.stop(False), 1)
        check(data, "after scan")

    try:
        for w, v in tests:
            data = h.encode([(0, w << 16, 2, v)] * 4)
            hold(data)
            input(describe(w, v) + " | Enter next, Ctrl+C clear > ")
            check(data, "after measurement")
    finally:
        hold(bytes(32))
        print("SRAM cleared and checked")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print("Offline preview only. Assumes ideal 0/5 V.")
        for pair in cases():
            print(describe(*pair))
    else:
        h.bench = run
        h.main()
