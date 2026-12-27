"""Offline S11D R3 6CH / 4 MHz / 20-bit build. No device or programmer I/O."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "docs/s11a"))
import six_voice as model

OUT = HERE / "ROM-Inst16-v3"
V3 = model.ROOT / "YM2163/Inst16_v3"
U4_SHA = "572cb123a9ec87ce77864cc8c85cb364e7a2fded3e0fe28e5bf8ae12c704a521"
U13_SHA = "b796fc3642ffc80eaa4bd485e576b3015b2a7933ec010002c9e5cd424ef53440"


def build():
    if not __debug__:
        raise RuntimeError("Run without -O so that model checks are active")
    assert json.loads((HERE / "pins.json").read_text("utf8")) == model.pins
    # The original research model defaults to the older recorder in slot 8.
    model.INST = (V3 / "U4_S11D_R2_Inst16_v3_Piano_SST39SF040.bin").read_bytes()
    model.WAVES = json.loads((V3 / "waves.json").read_text("utf8"))
    assert sha256(model.INST).hexdigest() == U4_SHA
    assert model.WAVES[8]["name"] == "Acoustic Piano"
    m = model.Study(20)
    assert m.frame == 252 and m.period == 42
    retained = (model.ROOT / "ROM/U13_S11D_R2_SST39SF040.bin").read_bytes()
    assert sha256(retained).hexdigest() == U13_SHA and retained == m.u13
    # Check all wave points, the bit-read mux and the new GROUP feedback.
    for a, value in enumerate(m.u4):
        slot = ((a >> 8) & 7) | ((a >> 4) & 8)
        pos = 2 * (a & 15) + ((a >> 11) & 1)
        sample = model.WAVES[slot]["levels"][pos if slot < 8 else (-pos) % 32]
        rbit = (a >> ((a >> 12) & 7)) & 1
        toggle = bool(a & 0x8000) and not (a & 0x10000)
        group = ((a >> 17) & 1) ^ toggle
        assert value == sample | rbit << 4 | group << 5
        assert (value & 31) == (model.INST[a] & 31)

    OUT.mkdir(exist_ok=True)
    sums = []
    images = []
    for chip, data in zip((4, 6, 10), m.images[:3], strict=True):
        dest = OUT / f"U{chip}_S11D_R3_6CH_4MHz_20bit_Inst16_v3_SST39SF040.bin"
        dest.write_bytes(data)
        saved = dest.read_bytes()
        assert saved == data and len(saved) == 524288
        images.append(saved)
        sums.append(f"{sha256(saved).hexdigest()}  {dest.name}\n")

    # Test the bytes read back from the files, alongside the unchanged R2 U13.
    m.u4, m.u6, m.u10 = images
    m.u13 = retained
    m.test()
    manifest = OUT / "SHA256SUMS.txt"
    manifest.write_text("".join(sums), encoding="ascii", newline="\n")
    assert manifest.read_bytes() == "".join(sums).encode("ascii")
    print("Keep R2 U13 unchanged:", U13_SHA)
    print("".join(sums), end="")


if __name__ == "__main__":
    build()
