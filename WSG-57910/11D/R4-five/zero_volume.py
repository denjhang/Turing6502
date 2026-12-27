"""Compare volume zero with stopped and running phase on a real R4. Never open a volume gate."""
import argparse
import json
import time
import wave
from pathlib import Path

from bench_five import board, CH, step
from tones_five import capture

# Keep both groups represented. The two sets use separated, non-octave test frequencies.
SETS = {'A': [71,58,77,64,81], 'B': [62,73,67,80,75]}
MODES = ('off', 'A', 'off', 'B', 'off', 'A', 'off', 'B', 'off')


def acquire(location,revision='R4'):
    with board(location, 'mute',revision) as p:
        p.record(dict(stage='params', sets=SETS, volume=0, clock=4000000, ticks=210))
        with capture(p.path.with_suffix('.wav')) as pos:
            for i, state in enumerate(MODES):
                if state == 'off':
                    for c in CH:
                        p.stop_step(c)
                    expected = [0]*5
                else:
                    expected = [step(n) for n in SETS[state]]
                    for c, note in enumerate(SETS[state]):
                        p.key(c,note)
                p.check('before',expected,mode=state,index=i)
                start, wall = pos(), time.monotonic()
                time.sleep(1.55)
                end = pos()
                if abs(end-start-(time.monotonic()-wall))>.075:
                    raise IOError('Capture position mismatch')
                p.record(dict(stage='window',name=state,start=start,end=end,index=i))
                p.check('after',expected,mode=state,index=i)
    return p.path


def report(path):
    import numpy as np
    rows = [json.loads(line) for line in path.read_text(encoding='utf8').splitlines()]
    if rows[-1].get('stage') != 'complete':
        raise ValueError('Incomplete run')
    params = next(row for row in rows if row.get('stage')=='params')
    windows = [row for row in rows if row.get('stage')=='window']
    with wave.open(str(path.with_suffix('.wav')),'rb') as w:
        assert w.getsampwidth()==2 and w.getnchannels()==2
        sr=w.getframerate()
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2)
    freqs = {s:[step(n)*params['clock']/params['ticks']/2**20 for n in notes] for s,notes in params['sets'].items()}
    lines=[path.name, 'Volume 0 on all channels. Steady-state Hann peak dBFS, +/- 1 Hz from each programmed pitch.',
           *[s+' Hz  '+' '.join(f'{f:.2f}' for f in fs) for s,fs in freqs.items()]]
    for chan, raw in enumerate(x.T):
        lines.append(f'Input {chan} min {raw.min()} max {raw.max()}')
        lines.append('mode   A0    A1    A2    A3    A4    B0    B1    B2    B3    B4    scan  audioRMS')
        groups={}
        for win in windows:
            a,b=round((win['start']+.22)*sr),round((win['end']-.12)*sr)
            assert 0<=a<b<=len(raw)
            sig=raw[a:b]/32768
            win_fn=np.hanning(len(sig))
            y=win_fn*(sig-sig.mean())
            size=1<<18
            spec=abs(np.fft.rfft(y,size))
            f=np.fft.rfftfreq(size,1/sr)
            db=20*np.log10(2*spec/win_fn.sum()+1e-12)
            def band(t,half):
                lo,hi=f.searchsorted([t-half,t+half])
                return max(db[lo:hi])
            peaks=[band(t,1) for fs in freqs.values() for t in fs]
            peaks.append(band(params['clock']/params['ticks'],40))
            power=2*(spec[(f>=100)&(f<=8000)]**2).sum()/(size*(win_fn**2).sum())
            peaks.append(10*np.log10(power+1e-24))
            mode=win['name']
            groups.setdefault(mode,[]).append(peaks)
            lines.append(f"{mode:4s} "+' '.join(f'{p:5.1f}' for p in peaks))
        if not {'A','B','off'}.issubset(groups):
            continue
        for j,mode in enumerate(freqs):
            sl=slice(5*j,5*j+5)
            med=lambda s: np.median(groups[s],axis=0)[sl]
            other='B' if mode=='A' else 'A'
            lines.append(f'{mode} median delta dB vs stopped    '+' '.join(f'{p:+5.1f}' for p in med(mode)-med('off')))
            lines.append(f'{mode} median delta dB vs other set  '+' '.join(f'{p:+5.1f}' for p in med(mode)-med(other)))
    return '\n'.join(lines)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    src=ap.add_mutually_exclusive_group(required=True)
    src.add_argument('--r4-location',type=int)
    src.add_argument('--analyze',type=Path,help='existing .jsonl log with matching .wav')
    args=ap.parse_args()
    log=args.analyze or acquire(args.r4_location)
    text=report(log)
    print(text)
    if not args.analyze:
        log.with_suffix('.txt').write_text(text+'\n',encoding='utf8')
