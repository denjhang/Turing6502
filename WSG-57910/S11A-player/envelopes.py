"""Player envelopes. Arrays use the state numbers in libvgm emu2413.c."""
from math import inf
import opll


def validate(env, slots=8):
    if not isinstance(env, dict) or env.get('mode') not in ('adsr', 'draw'):
        raise ValueError('Choose ADSR or Draw')
    period = env.get('period', 16.667)
    if type(period) not in (int, float) or not 4 <= period <= 250:
        raise ValueError('Update must be between 4 and 250 ms')
    waves = env.get('waves', [-1]*5)
    if not isinstance(waves, list) or len(waves) != 5 or any(type(w) != int or not -1 <= w < slots for w in waves):
        raise ValueError('Expected five stage waveforms')
    out = dict(mode=env['mode'], period=period, waves=waves.copy())
    if env['mode'] == 'adsr':
        if any(k in env for k in ('attack','decay','sustain','release')):
            raise ValueError('Reload the editor to use YM2413 rate parameters')
        out.update(opll.validate(env))
    else:
        rows = env.get('curves')
        if not isinstance(rows, list) or len(rows)!=5:
            raise ValueError('Draw requires five stages')
        for row in rows:
            if not isinstance(row,list) or not 1<=len(row)<=32 or any(type(v)!=int or not 0<=v<=15 for v in row):
                raise ValueError('Each stage needs 1 to 32 levels from 0 to 15')
        out['curves'] = [row.copy() for row in rows]
    return out


def points(env, key, gate, limit=inf, origin=0, memory=None):
    """Milliseconds, gain, stage. Each voice carries its own residual level."""
    if env['mode']=='adsr':
        yield from opll.points(env,key,gate,limit,origin,memory)
        return
    period = env['period']
    old = memory.get('draw_gain',0.) if memory is not None else 0.
    gain = old
    step = 0
    for stage in (opll.DAMP,opll.ATTACK,opll.DECAY,opll.SUSTAIN):
        # One zero means immediate damping. A whole silent update here can
        # consume the entire gate of a short re-key before attack even starts.
        if stage==opll.DAMP and (not old or env['curves'][stage]==[0]):
            continue
        for value in env['curves'][stage]:
            t = step*period
            if t>=min(gate,limit):
                break
            gain = (old if stage==opll.DAMP else 1.)*value/15
            yield t,gain,stage
            step += 1
    # Sustain holds its last bar until key-off. Early release can interrupt
    # any stage and scales the level actually reached at key-off.
    at_off = gain
    release = env['curves'][opll.RELEASE]
    for i,value in enumerate(release+[0]):
        t = gate+i*period
        if t>=limit:
            break
        gain = at_off*value/15
        yield t,gain,opll.RELEASE
    if memory is not None:
        memory['draw_gain'] = gain
