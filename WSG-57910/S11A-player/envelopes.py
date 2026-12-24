"""Host-side S11D R2 envelopes. All durations below are in milliseconds."""
from math import ceil, exp


def validate(env, slots=8):
    if not isinstance(env, dict) or env.get('mode') not in ('piano', 'adsr', 'draw', 'ym'):
        raise ValueError('Invalid envelope mode')
    result = {'mode': env['mode']}
    for key, default, low, high in [('period', 16.667, 4, 250), ('attack', 20, 0, 5000),
                                    ('decay', 250, 0, 5000), ('sustain', 8, 0, 15),
                                    ('release', 160, 0, 5000), ('ym', 0, 0, 3)]:
        x = env.get(key, default)
        if type(x) not in (int, float) or not low <= x <= high or (key != 'period' and type(x) != int):
            raise ValueError('Invalid envelope ' + key)
        result[key] = x
    result['sus'] = env.get('sus') is True
    waves = env.get('waves', [-1]*4)
    if not isinstance(waves, list) or len(waves) != 4 or any(type(x) != int or not -1 <= x < slots for x in waves):
        raise ValueError('Expected four ADSR waveform slots')
    result['waves'] = waves.copy()
    bars = env.get('bars', [15]*32)
    if not isinstance(bars, list) or len(bars) != 32 or any(type(x) != int or not 0 <= x <= 15 for x in bars):
        raise ValueError('Expected 32 levels from 0 to 15')
    result['bars'] = bars.copy()
    return result


def points(env, gate, limit, tau=.7, decay=1, switch=None):
    """Yield relative ms and gain, including exact segment ends and key-off.

    Skip long plateaux. A zero bar can be followed by a nonzero bar.
    YM2163 data sheet fig. 2 gives the shapes, not a bit-exact envelope ROM.
    """
    mode, period = env['mode'], env['period']
    release = env['release']
    if mode == 'piano':
        def held(t):
            dt = t / (1000*decay)
            return .39*exp(-dt/.089) + .61*exp(-dt/tau)
        release, changing = 200, 18000
        knots = []
    elif mode == 'adsr':
        a, d, s = env['attack'], env['decay'], env['sustain']/15
        def held(t):
            if t < a:
                return t/a
            if t < a+d:
                return 1-(1-s)*(t-a)/d
            return s
        changing, knots = a+d, [a, a+d]
    elif mode == 'draw':
        def held(t):
            return env['bars'][min(31, int(t/period+1e-9))]/15
        changing, knots = 31*period, []
    else:
        y, sus = env['ym'], env['sus']
        def held(t):
            if y == 1:
                return min(1, t/60)
            if y == 3:
                return 1
            if t < 60:
                return 1-t/120
            return .5 if y == 2 else max(0, (1260-t)/2400)
        changing = (1260, 60, 60, 0)[y]
        knots = [60] if y != 3 else []
        # E0 SUS follows the original decay through key-off. The dashed
        # E0 short damper slope is approximately 120 ms per full scale.
        if y == 0 and sus:
            gate, release = 1260, 0
        else:
            release = 1200 if sus else (120*held(gate), 120, 60, 0)[y]
    end = gate + release
    times = {0, gate, end}
    if switch is not None:
        times.add(switch)
    times.update(t for t in knots if t < gate)
    width = min(changing, gate, limit)
    times.update(i*period for i in range(1, int(width/period+1e-9)+1))
    if gate < limit:
        times.update(gate+i*period for i in range(1, ceil(min(limit-gate,release)/period)))
    gain = held(gate)
    for t in sorted(times):
        if t >= limit or t > end:
            break
        if t >= end:
            value = 0
        elif t < gate:
            value = held(t)
        elif mode == 'piano':
            value = held(t)*exp(-(t-gate)/47.5)
        else:
            value = gain*(end-t)/release
        yield t, value
