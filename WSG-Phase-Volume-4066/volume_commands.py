"""015B only. Generate FT232H MPSSE transfers; no USB access.
Entry and exit: C inputs, D=0xE8|step. U6 and SRAM released, D4 low.
The caller owns the bus and must retain the state across batches.
"""
from dataclasses import dataclass

IDLE = 0xE8
RELEASE = bytes((0x82, 0, 0))


def d(step):
    return bytes((0x80, IDLE | step, 255)) * 8


@dataclass(frozen=True)
class State:
    step: int = 0
    volume: int | None = None

    def __post_init__(self):
        if type(self.step) is not int or not 0 <= self.step < 8:
            raise ValueError("step 0..7")
        if self.volume is not None and (type(self.volume) is not int or not 0 <= self.volume < 16):
            raise ValueError("volume 0..15")

    def change(self, step=None, volume=None):
        nxt = State(self.step if step is None else step,
                    self.volume if volume is None else volume)
        if nxt.volume is None:
            raise ValueError("initialize with volume=0")
        if self.volume is None and nxt.volume != 0:
            raise ValueError("mute on initialization")
        if nxt.volume == self.volume and not (self.step < 4 <= nxt.step):
            return d(nxt.step), nxt
        # Every rising D2 edge, including a step-bank change, clocks U7.
        low = nxt.step & 3
        payload = (d(self.step) + d(low) + bytes((0x82, nxt.volume, 15))
                   + d(low) + d(low | 4) + d(nxt.step) + RELEASE + d(nxt.step))
        return payload, nxt


def check(old, payload, new):
    port, bus, direction = IDLE | old.step, None, 0
    q, edges, stable, hold = old.volume, 0, 0, 0
    assert len(payload) % 3 == 0
    for i in range(0, len(payload), 3):
        op, value, mask = payload[i:i+3]
        if op == 0x82:
            assert mask in (0, 15) and not hold
            direction, bus, stable = mask, value & 15, 0
        else:
            assert op == 0x80 and mask == 255 and (value & 248) == IDLE
            if not (port & 4) and value & 4:
                assert direction == 15 and stable >= 8 and (port ^ value) == 4
                q, edges, hold = bus, edges + 1, 8
            port = value
            stable += 1
            hold = max(0, hold - 1)
    assert not direction and not hold and port == (IDLE | new.step)
    assert q == new.volume and edges == int(old.volume != new.volume or old.step < 4 <= new.step)


if __name__ == "__main__":
    count = 0
    for s in range(8):
        start = State(s)
        check(start, *start.change(volume=0))
        for v in range(16):
            old = State(s, v)
            for t in range(8):
                check(old, *old.change(step=t))
                for w in range(16):
                    check(old, *old.change(t, w))
                    count += 1
    try:
        check(State(3, 7), d(4), State(4, 7))
    except AssertionError:
        print("Rejected unguarded step 3 -> 4")
    else:
        raise RuntimeError("unprotected D2 edge")
    print(count, "state pairs, 1024 step-only changes and 8 initializations passed offline")

