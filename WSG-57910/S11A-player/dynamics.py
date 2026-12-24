"""Song-level MIDI dynamics and the last, physical four-bit conversion."""
import json
import math
from bisect import bisect_left, bisect_right
from pathlib import Path
from statistics import fmean


CURVES = json.loads(Path(__file__).with_name('inst16-volume.json').read_text('utf8'))
if len(CURVES) != 16:
    raise ValueError('Expected 16 Inst16 calibration rows')
TABLES = []
for slot, row in enumerate(CURVES):
    amps = (0., *(10**(v/20) for v in row['relative_db'][1:]))
    if (row['wave'] != slot or len(amps) != 16 or amps[-1] != 1 or
            not all(math.isfinite(v) and 0 < v <= 1 for v in amps[1:])):
        raise ValueError(f'Bad calibration slot {slot}')
    # Drop reversed steps but always retain full scale and mute.
    usable = [(0., 0)]
    for code, amp in enumerate(amps[1:-1], 1):
        if usable[-1][0] < amp < 1:
            usable.append((amp, code))
    usable.append((1., 15))
    TABLES.append((amps, tuple((a[0]+b[0])/2 for a,b in zip(usable,usable[1:])),
                   tuple(code for _,code in usable)))


def table(wave, cfg):
    if not cfg.get('calibrated', True):
        return None
    # Standard shares the four basic shapes only.
    if not cfg.get('ymRom') and wave not in (0,1,2,4):
        return None
    if cfg.get('pianoRom') and wave==8:
        # The old recorder calibration cannot be used for acoustic piano.
        return ESTIMATED
    return TABLES[wave]


def code(wave, target, cfg):
    target = min(1., max(0., target))
    t = table(wave,cfg)
    if t is None:
        return round(15*target)
    return t[2][bisect_left(t[1],target)]


# A common response for the logical slider. Each waveform is still inverted
# against its own measured curve, including when a stage changes the wave.
REFERENCE = tuple(fmean(t[0][i] for t in TABLES) for i in range(16))
ESTIMATED = (REFERENCE, tuple((a+b)/2 for a,b in zip(REFERENCE,REFERENCE[1:])), tuple(range(16)))


def amplitude(wave, level, cfg):
    """Interpolate a fractional control position before hardware quantization."""
    if table(wave, cfg) is None:
        return level
    pos = min(15., max(0., level * 15))
    i = min(int(pos), 14)
    return REFERENCE[i] + (pos-i)*(REFERENCE[i+1]-REFERENCE[i])


def rank(values, v):
    # All occurrences of a repeated velocity have the same midrank.
    return (bisect_left(values,v)+bisect_right(values,v))/(2*len(values))


def stats(notes):
    def summary(values):
        return [min(values), fmean(values), max(values)]
    effective = sorted(n[3] for n in notes if n[3] > 0)
    levels = summary(effective)
    return dict(raw=summary(getattr(notes,'raw',effective)), effective=levels,
                _sorted=effective, meanRank=rank(effective,levels[1]),
                muted=getattr(notes,'muted',0), count=len(effective))


class Mapping:
    """Whole-file velocity to normalized, unquantized control position."""
    def __init__(self, song, cfg):
        self.lo, self.mid, self.hi = song['effective']
        self.peak = cfg['volume']/15
        # Keep the sorted file local. The preview only needs the rank of the
        # mean and the two endpoints, even when editing a different patch.
        self.info = song.copy()
        self.values = self.info.pop('_sorted', None)
        self.info['levels'] = [15*self[v] for v in song['effective']]

    def __getitem__(self, v):
        if v<=0:return 0.
        if v>=self.hi:return self.peak
        if v<=self.lo:return 1/15
        span = self.mid-self.lo if v<self.mid else self.hi-self.mid
        linear = .5 + .5*(v-self.mid)/span
        if self.values is not None:
            p = rank(self.values,v)
        elif v==self.mid:
            p = self.info['meanRank']
        else:
            raise ValueError('Full velocity distribution required')
        # Spread dense clusters without throwing away their velocity spacing.
        fraction = .9*p + .1*linear
        return 1/15 + fraction*(self.peak-1/15)


def render(points, cfg, peak, previous=None):
    """Apply both envelope types in the same relative control space."""
    import opll
    for ms, gain, stage in points:
        w = cfg['env']['waves'][stage]
        if w<0:w=cfg['wave']
        scale = previous if stage==opll.DAMP and previous is not None else peak
        target = amplitude(w,scale*gain,cfg)
        yield ms,target,stage,w,min(cfg['volume'],code(w,target,cfg))


def preview(points, cfg, peak, previous=None):
    """Append predicted amplitude at the actual code, without accessing USB."""
    for row in render(points, cfg, peak, previous):
        wave, value = row[3:]
        curve = table(wave, cfg)
        yield (*row, curve[0][value] if curve else value/15)
