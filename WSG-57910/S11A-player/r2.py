"""WSG S11D R2. Only parameter traffic goes to the FT232H."""
from contextlib import contextmanager
import sys
import time

# Reuse only the MIDI parser, musical controls, timing constants and device lookup.
from s11a import (BOARD, RUN, CLOCKS, DEFAULT_CLOCK, FRAME_TICKS, LOCATION,
                   WAVES, clock_hz, device, parse as parse_notes, arrange as allocate,
                   resume as seek)
from dynamics import CURVES

sys.path.insert(0, str(BOARD/'11D'/'R2'))
from port_r2 import R2Port, plan, low
sys.path.insert(0, str(BOARD/'11B'))
from bench import transport
from music_timer import music_timer

def parse(path,cancel,drums=False):
    return parse_notes(path,cancel,drums,controllers=True)


def arrange(notes, cfg, cancel, attacks=None):
    return allocate(notes, cfg, cancel, attacks, precise=True)


def resume(events, offset):
    # A silent attack or a zero inside a drawn shape still needs its pitch.
    return seek(events, offset, include_silent=True)


@contextmanager
def link():
    with transport(LOCATION, fast=True) as tx:
        p = R2Port(tx)
        try:
            yield p
        finally:
            if p.fault:
                # Withdraw REQ and deselect. A broken link cannot guarantee mute.
                tx(low(128), 0)


def snapshot(p):
    def read():
        return [p.read_byte(c, j) for j in range(6) for c in range(4)]
    a, b = read(), read()
    voices = []
    for c in range(4):
        row = b[c::4]
        k = sum((v >> 4) << (4*j) for j, v in enumerate(row[:5]))
        phase = None if k or a[c::4]!=row else sum((v & 15) << (4*j) for j,v in enumerate(row[:5]))
        voices.append([k, phase, (row[5] >> 4) & 7, row[5] & 15])
    return dict(raw=a, second=b, same=a==b, voices=voices, time=time.strftime('%H:%M:%S'))


def chunks(events, cancel=None):
    """Plan every write before opening USB. Start with muted voices at step zero."""
    steps, tones = [0]*4, [0]*4
    for tick, group in events:
        if cancel is not None and cancel.is_set():
            return
        writes = []
        for ch, (_, step, tone, attack) in group.items():
            if attack:
                writes.extend((ch, op, code) for op, code in plan(steps[ch], step))
                steps[ch] = step
            if tone != tones[ch]:
                writes.append((ch, 5, tone))
                tones[ch] = tone
        yield tick, writes, group


def mute(p):
    for c in range(4):
        p.request(c, 5, 0)
    for c in range(4):
        p.set_step(c, 0)


def perform(p, blocks, cancel, begin, end, sent, switching=None, timing=None):
    count = 0
    voices = [None]*4
    try:
        mute(p)
        if any(p.read_byte(c,5) for c in range(4)):
            raise IOError('R2 mute check failed. Check the board and ROMs.')
        with music_timer() as until:
            start = time.perf_counter_ns()
            begin(start / 1e9)
            for writes, group in blocks(until,start):
                if cancel.is_set():
                    break
                for command in writes:
                    before = time.perf_counter_ns()
                    p.request(*command)
                    elapsed = time.perf_counter_ns()-before
                    if timing is not None:
                        timing['maxRequestMs'] = max(timing['maxRequestMs'],elapsed/1e6)
                        timing['requestsOver5ms'] += elapsed >= 5_000_000
                        if elapsed >= 5_000_000:
                            timing['lastSlow'] = dict(at=round((before-start)/1e9,4),
                                                       voice=command[0],op=command[1],
                                                       ms=round(elapsed/1e6,3))
                    count += 1
                for ch, row in group.items():
                    voices[ch] = row
                sent(voices.copy(), count)
    finally:
        if not p.fault:
            mute(p)
    if switching is None or not switching.is_set():
        end(snapshot(p))
