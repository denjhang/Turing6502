"""R3c silent write test. C7 must be on RDATA, monitor off. Rewrites all six voices."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'R3'))
from bench_r3 import R3, low, high, step, transport

CHANNELS = range(6)
KEYS = (64, 81, 67, 71, 58, 77)
STRESS = [('constant', 0), ('C0-2', 7), ('C3-5', 56), ('D0-4', 31), ('D5', 32)]
U6_HASH = 'e417791d3e8ee04f64f8bca4c52998452b401a6ecd1be7ba87da4ac8ef79d75d'


def digit_codes():
    """R3c retains U6 from R3. Derive the five alphabets before opening USB."""
    path, = (HERE.parent/'R3/ROM-Inst16-v3').glob('U6_*.bin')
    rom = path.read_bytes()
    if sha256(rom).hexdigest() != U6_HASH:
        raise ValueError('Unexpected R3 U6 image')
    result = []
    for j, op in enumerate((5, 6, 1, 2, 3)):
        base = 64 if j >= 3 else 0
        table = {}
        for v in range(base, base+56):
            a = (v << 12) | (op << 8)
            if rom[a] >> 4 == rom[a | 240] >> 4:
                table.setdefault(rom[a] >> 4, v)
        if len(table) != 16:
            raise ValueError(f'Incomplete digit alphabet at j{j}')
        result.append(table)
    return result


def guard(tx, record):
    tx(low(128)+high(0)+b'\x83', 1)
    time.sleep(.002)
    for mask in (0, 31, 32, 63, 0):
        data = tx((low(128|mask)+low(128))*32 + b'\x83'*64, 64)
        count = sum(bool(s & 64) for s in data)
        record(dict(stage='CS# high, REQ low', mask=mask, ack_high=count, samples=len(data)))
        if len(data) != 64 or count > 3:
            raise IOError(f'Idle ACK high on {count}/{len(data)} samples, mask={mask}. Writes disabled.')


def markers(i):
    # Every column has exactly one instance of each of six distinct nonzero digits.
    return [sum((1+(c+i+4*j)%15) << (4*j) for j in range(5)) for c in CHANNELS]


def compare(record, stage, target, got, **info):
    differences = []
    for c, (want, seen) in enumerate(zip(target, got, strict=True)):
        if seen == want:
            continue
        text = f'CH{c} expected {want:05X} got {seen:05X}'
        for j in range(5):
            digit = seen >> (4*j) & 15
            if digit != want >> (4*j) & 15:
                matches = [str(k) for k, value in enumerate(target) if value >> (4*j) & 15 == digit]
                text += f" j{j}={digit:X} matches CH{','.join(matches)}" if matches else f' j{j}={digit:X} unmatched'
        differences.append(text)
    record(dict(stage=stage, expected=target, actual=got, differences=differences, **info))
    if differences:
        raise IOError(f"{stage}: " + ' / '.join(differences))


def verify(p, record, rounds, codes):
    p.mute()
    for c in CHANNELS:
        p.stop_step(c)
    for value in (0, 16, 0):
        for c in CHANNELS:
            p.req(c, 5, value)
        got = [p.read(c, 5) for c in CHANNELS]
        record(dict(stage='tone', expected=value, actual=got))
        if got != [value]*6:
            raise IOError(f'Tone expected {value:02X}: ' + ', '.join(
                f'CH{c} got {v:02X}' for c, v in enumerate(got) if v != value))

    def read():
        return [p.pitch(c) for c in CHANNELS]

    for i in range(rounds):
        expected = markers(i)
        for c, word in enumerate(expected):
            for j, alphabet in enumerate(codes):
                p.req(c, j, alphabet[word >> (4*j) & 15])
        for number in (1, 2):
            compare(record, 'markers', expected, read(), iteration=i, sample=number)

        # Preserve the original R3 masks, key order, pattern and transfer count.
        for mode, mask in STRESS:
            for c, note in enumerate(KEYS):
                p.key(c, note)
            want = list(map(step, KEYS))
            compare(record, mode, want, read(), iteration=i, sample='before')
            p.tx(low(0)+high(0), 0)
            fn = low if mode.startswith('D') else high
            block = (fn(mask)+fn(0))*500
            start = time.monotonic()
            for _ in range(240):
                p.tx(block, 0)
            p.tx(b'\x83', 1)
            elapsed = time.monotonic()-start
            # Retain the second read without rewriting, even if the first differs.
            after, again = read(), read()
            compare(record, mode, want, after, iteration=i, sample='after', seconds=elapsed, again=again)
            compare(record, mode, want, again, iteration=i, sample='again')


def run(tx, record, rounds, codes):
    p = None
    try:
        guard(tx, record)
        p = R3(tx)
        verify(p, record, rounds, codes)
    finally:
        try:
            if p and not p.fault:
                p.mute()
                for c in CHANNELS:
                    p.stop_step(c)
        finally:
            # On handshake loss disable both memory drivers. Keep monitor off.
            ok = bool(p and not p.fault)
            tx(low(0 if ok else 128), 0)
            record(dict(stage='shutdown', clear_ack=ok, cs_disabled=not ok,
                        transactions=p.count if p else 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--wired-r3c', action='store_true', required=True)
    parser.add_argument('--location', type=int, required=True)
    parser.add_argument('--rounds', type=int, default=1, choices=range(1, 10))
    args = parser.parse_args()
    codes = digit_codes()
    dest = HERE/'runs'/(datetime.now().strftime('%Y%m%d-%H%M%S')+'-r3c.jsonl')
    dest.parent.mkdir(exist_ok=True)
    print(dest, flush=True)
    with dest.open('x', encoding='utf8') as f:
        def record(row):
            print(json.dumps(row), file=f, flush=True)
            print(row, flush=True)
        record(dict(stage='R3c silent', start=datetime.now().astimezone().isoformat(),
                    location=args.location, rounds=args.rounds, u6=U6_HASH))
        try:
            with transport(args.location, fast=True) as tx:
                run(tx, record, args.rounds, codes)
        except Exception as exc:
            record(dict(error=str(exc)))
            raise
        record(dict(stage='silent checks passed, audio untested'))


if __name__ == '__main__':
    main()
