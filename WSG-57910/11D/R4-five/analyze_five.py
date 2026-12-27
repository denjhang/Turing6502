"""Measure an existing R4 USB recording, or a legacy R3 tones recording. No device I/O."""
import argparse
import json
import wave
from pathlib import Path

import numpy as np


def analyze(path):
    if path.with_suffix('.jsonl').is_file():
        rows = [json.loads(line) for line in path.with_suffix('.jsonl').read_text(encoding='utf8').splitlines()]
        targets = next(row['hz'] for row in rows if row.get('stage') == 'parameters')
        windows = [(row['name'], row['ch'], row['start'], row['end']) for row in rows if row.get('stage') == 'window']
    else:
        info = json.loads(path.with_suffix('.json').read_bytes())
        targets, windows = info['nominal_Hz'], info['windows']
    with wave.open(str(path), 'rb') as wav:
        assert wav.getsampwidth() == 2 and wav.getframerate() == 48000
        rate = wav.getframerate()
        raw = np.frombuffer(wav.readframes(wav.getnframes()), dtype='<i2').reshape(-1, wav.getnchannels())
    nfft = 1 << 19
    f = np.fft.rfftfreq(nfft, 1/rate)
    yield f'{path.name}  {rate} Hz  {len(raw)/rate:.3f} s  expected Hz {targets}'
    yield 'Hann, trim first 120 / last 80 ms; peak Hz/dBFS. CH peaks within +/-3 Hz; scan bands +/-40 Hz.'
    for i, data in enumerate(raw.T):
        yield f'Input {i}  min {data.min()}  max {data.max()}  rail samples {np.count_nonzero((data == -32768) | (data == 32767))}'
        yield 'window    main[150-1000]  high[10k-22k]  15873-band  19048-band  CH0 onward'
        for name, channels, start, end in windows:
            assert 0 <= start < end <= len(raw)/rate
            x = data[round((start+.12)*rate):round((end-.08)*rate)]/32768
            assert 0 < len(x) <= nfft
            w = np.hanning(len(x))
            db = 20*np.log10(2*abs(np.fft.rfft((x-x.mean())*w, nfft))/w.sum()+1e-12)

            def peak(lo, hi):
                a, b = f.searchsorted([lo, hi])
                k = a + np.argmax(db[a:b])
                return f'{f[k]:.2f}/{db[k]:.1f}'

            bands = [(150, 1000), (10000, 22000), (15833, 15913), (19008, 19088)]
            peaks = [peak(t-3, t+3) if not channels or c in channels else '-' for c,t in enumerate(targets)]
            yield f'{name:9s} ' + '  '.join([peak(*b) for b in bands]+peaks)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('wav', type=Path)
    ap.add_argument('--report', type=Path)
    args = ap.parse_args()
    text = '\n'.join(analyze(args.wav)) + '\n'
    print(text, end='')
    if args.report:
        with args.report.open('x', encoding='utf8') as report:
            report.write(text)
