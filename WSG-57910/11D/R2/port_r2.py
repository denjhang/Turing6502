"""S11D R2 only. The caller supplies a synchronous MPSSE transport. No device access on import."""
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "docs/s11a"))
from pitch_order import plan


def low(v):
    return bytes((0x80, v, 0xff))


def high(v):
    return bytes((0x82, v, 0x3f))  # ACK and RDATA always inputs


class R2Port:
    def __init__(self, tx):
        self.tx = tx
        self.fault = True
        tx(low(128) + high(0), 0)
        self.wait_ack(False)
        tx(low(0), 0)
        self.fault = False

    def wait_ack(self, state):
        deadline = monotonic() + 0.25
        while monotonic() < deadline:
            value, = self.tx(b'\x83', 1)
            if bool(value & 64) == state:
                return value >> 7
        raise TimeoutError(f"S11D R2 C6 did not reach {int(state)}")

    def request(self, voice, op, v):
        if self.fault:
            raise RuntimeError("Handshake previously failed. Check wiring before restarting.")
        if voice not in range(4) or op not in range(8) or v not in range(128):
            raise ValueError((voice,op,v))
        if (op == 6 and v >= 120) or (op == 7 and v < 120):
            raise ValueError((op,v))
        d = voice | (op << 2) | ((v & 64) >> 1)
        self.fault = True
        self.tx(low(d) + high(v & 63) * 4 + low(d | 64), 0)
        try:
            self.wait_ack(True)
        finally:
            self.tx(low(d), 0)
        result = self.wait_ack(False)
        self.fault = False
        return result

    def set_step(self, ch, k, previous=None):
        # Only pass previous=None during muted startup.
        for op, v in plan(previous, k):
            self.request(ch, op, v)

    def read_byte(self, ch, j):
        if j not in range(6):
            raise ValueError(j)
        return sum(self.request(ch, j if j < 5 else 7, 120+b) << b for b in range(8))

    def silent_check(self):
        for c in range(4):
            self.request(c, 5, 0)
        for c,k in enumerate((0x12345, 0x10000, 0x04bb2, 0xfffff)):
            self.set_step(c,k)
            self.request(c,5,(c+1)<<4)
        for c,k in enumerate((0x12345, 0x10000, 0x04bb2, 0xfffff)):
            actual = sum((self.read_byte(c,j)>>4) << (4*j) for j in range(5))
            if actual != k or self.read_byte(c,5) != (c+1)<<4:
                raise IOError((c,k,actual))
        for c in range(4):
            self.request(c,5,0)
            self.set_step(c,0)


if __name__ == "__main__":
    import test_small_patch as sim

    class Loopback:
        def __init__(self):
            self.board = sim.Model()
            self.ack = self.bit = self.d = self.h = 0

        def __call__(self, data, count):
            if count:
                assert count == 1 and data == b'\x83'
                return bytes([self.ack | self.bit << 7])
            for j in range(0,len(data),3):
                op, val, mask = data[j:j+3]
                if op == 0x82:
                    assert mask == 63 and not self.ack
                    self.h = val & 63
                else:
                    assert op == 0x80 and mask == 255
                    if val & 64:
                        assert val == self.d | 64 and not self.ack
                        self.bit = self.board.send(val&3, val>>2&7, self.h | (val&32)<<1)
                    if self.ack:
                        assert val == self.d & ~64
                    self.ack = val & 64
                    self.d = val
            return b''

    bus = Loopback()
    port = R2Port(bus)
    port.silent_check()
    assert bus.board.k == [0]*4 and not any(bus.board.tone)
    print("R2 offline pin packing and silent check passed")
