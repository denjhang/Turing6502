"""YM2413 melodic carrier EG. Produces control events only, never PCM.

Reference: libvgm emu/cores/emu2413.c v1.5.9, melodic carrier.
"""
from math import inf, ceil
from functools import lru_cache

CLOCK = 3579545
HZ = CLOCK / 72
ATTACK, DECAY, SUSTAIN, RELEASE, DAMP = range(5)
# Neutral gate for an empty editor. No instrument ROM or factory tones.
INIT = dict(ar=15, dr=0, sl=0, rr=15, eg=True, sus=False, ksr=False,
            ksl=0, am=False, vol=0)


def validate(src):
    out = {}
    for k in ('ar','dr','sl','rr','vol','ksl','eg','sus','ksr','am'):
        v = src.get(k, INIT[k])
        if type(v) is not type(INIT[k]) or not 0 <= v <= (3 if k=='ksl' else 15):
            raise ValueError('Invalid YM2413 '+k.upper())
        out[k] = v
    return out


@lru_cache(maxsize=128)
def pitch(key):
    # WSG MIDI mapping starts each octave at C. Clamp the OPLL key code only.
    block = min(7, max(0, key//12-1))
    fnum = round(440 * 2**((key-69)/12) * 2**(19-block) / HZ)
    return block, min(511, fnum)


def scaling(e, key):
    b, f = pitch(key)
    k = 2*b + (f>>8)
    kl = (0,9,12,13.875,15,16.125,16.875,17.625,18,18.75,19.125,19.5,19.875,20.25,20.625,21)
    v = max(0, int(2*kl[f>>5] - 6*(7-b)))
    scale = int((v >> (3-e['ksl'])) / .375) if e['ksl'] else 0
    return k if e['ksr'] else k>>2, scale


def rate(n, k):
    return (min(15, n+(k>>2)), k&3) if n else (0,0)


def release_rate(e):
    return 5 if e['sus'] else e['rr'] if e['eg'] else 7


# Each bit selects an EG increment. 4, 5, 6 or 7 active positions per 8.
PATTERN = (0xaa,0xba,0xee,0xfe)
AMPLITUDE = tuple(10**(-.375*i/20) if i<124 else 0. for i in range(128))


def increments(start, h, l, attack):
    """Skip inactive prescaler ticks. Yield absolute EG tick and shift or delta."""
    if not h:
        return
    mask = PATTERN[l]
    if h < (12 if attack else 13):
        unit = 1 << (13-h)
        group = start//unit
        while True:
            if mask >> (group&7) & 1:
                t = group*unit
                if attack:
                    for x in range(max(t,start+1),t+4):
                        yield x,4
                elif t>start:
                    yield t,1
            group += 1
    else:
        t = start
        while True:
            t += 1
            i = (t&12)>>1
            if attack:
                yield t,16-h-((mask>>i)&1)
            elif h==15:
                yield t,2
            elif h==14:
                yield t,1+((mask>>i)&1)
            elif mask>>(i | (t&1)) & 1:
                yield t,1


def trace(e, key, gate, stop, base=0, previous=127):
    """Carrier transitions after tick n. Key-off precedes tick gate+1."""
    k, _ = scaling(e,key)
    off, end = base+gate, base+stop
    t, a, state = base, previous, DAMP
    speeds = (e['ar'], e['dr'], 0 if e['eg'] else e['rr'], release_rate(e), 12)
    yield 0,state,a
    while t < end:
        if t==off:
            state = RELEASE
            yield t-base+1,state,a
        until = end if state==RELEASE else min(off,end)
        h,l = rate(speeds[state],k)
        # Comparators also run on eligible clocks with no increment.
        check = inf
        if state==DAMP and a>=123:
            check = (t+2)&~1 if h==12 else t+1
        if state==DECAY and a>>3==e['sl']:
            check = t+1
        steps = increments(t,h,l,state==ATTACK)
        while True:
            if a==127 and state!=ATTACK and check==inf:
                t = until
                break
            nxt,delta = next(steps,(inf,0))
            if check<nxt:
                nxt,delta = check,0
            if nxt>until or nxt==inf:
                t = until
                break
            t = nxt
            old = state
            if state==ATTACK:
                a = max(0,a-(a>>delta)-1)
                if a==0:
                    state = DECAY
            else:
                a = min(127,a+delta)
                if state==DAMP and a>=123:
                    state = ATTACK
                    if rate(e['ar'],k)[0]==15:
                        state,a = DECAY,0
                elif state==DECAY and a>>3==e['sl']:
                    state = SUSTAIN
            yield t-base,state,a
            if old!=state or t==until:
                break


def points(e,key,gate,limit=inf,origin=0,memory=None):
    """Return (ms, linear gain, state). Update is a write interval, not EG speed."""
    _,ksl = scaling(e,key)
    offset = ksl+8*e['vol']
    period = e['period']
    prev = 127 if memory is None else memory.get('level',127)
    base = round(origin*HZ/1000)
    held = round((origin+gate)*HZ/1000)-base
    stop = max(0,round((origin+limit)*HZ/1000)-base) if limit!=inf else inf
    rows = list(trace(e,key,held,stop,base,prev))
    if not rows:
        return
    if memory is not None:
        memory['level'] = rows[-1][2]
    # Sample changed values on the next host boundary. Always retain stage
    # edges. Several virtual changes may coincide in time; keep the last.
    times = {0.}
    last = None
    for tick,st,a in rows:
        t = tick*1000/HZ
        if st!=last:
            times.add(t)
            last = st
        times.add(ceil(t/period)*period)
    end = rows[-1][0]*1000/HZ
    if e['am']:
        times.update(i*period for i in range(1, int(min(limit,end)/period)+1))
    idx = 0
    for t in sorted(times):
        if t>=limit:
            break
        tick = int(t*HZ/1000+1e-7)
        while idx+1<len(rows) and rows[idx+1][0]<=tick:
            idx+=1
        _,st,a = rows[idx]
        if e['am']:
            phase = ((base+tick)//64)%210
            a += min(phase,210-phase)//8
        yield t,AMPLITUDE[min(127,a+offset)],st
