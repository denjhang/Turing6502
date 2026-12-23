"""U6 only. SST39SF040 raw x8. A10..8 = D2..0, A7..0 = U3 Q7..0."""
from pathlib import Path
from hashlib import sha256

folder = Path(__file__).resolve().parent
name = "U6_SST39SF040_STEP0-7.bin"

def build():
    data = bytearray([0xff]) * (512 * 1024)
    for step in range(8):
        for bank in range(8):
            for point in range(32):
                address = (step << 8) | (bank << 5) | point
                data[address] = (bank << 5) | ((point + step) & 31)
    return bytes(data)

if __name__ == "__main__":
    raw = build()
    (folder / name).write_bytes(raw)
    digest = sha256(raw).hexdigest()
    (folder / "SHA256.txt").write_text(f"{digest}  {name}\n", encoding="ascii")
    print(name, len(raw), digest)
