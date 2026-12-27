"""Reclassify the two R3 logs and replay one-edge faults. No FTDI or file writes."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from build import HERE, CHANGED, load, KEEP6
from verify import pin_model

ROOT = HERE.parent
rom = {u:load(HERE/'ROM',u) for u in CHANGED}
rom[6] = load(ROOT/'R3/ROM-Inst16-v3',6,KEEP6)
Bench = pin_model({'R3c':(json.loads((HERE/'pins.json').read_bytes()),rom)}).Bench


def digit(word, j):
    return (word >> (4*j)) & 15


def sources(words, dst, j, value):
    return tuple(ch for ch, word in enumerate(words)
                 if ch != dst and digit(word, j) == value)


def labels(channels):
    return '/'.join(map(str, channels)) or '-'


def classify(filename):
    path = ROOT/'R3/runs'/filename
    rows = [json.loads(line) for line in path.read_text('utf8').splitlines()]
    print('\n', filename, 'SHA256', sha256(path.read_bytes()).hexdigest())
    print('Log line / stimulus / affected CH / expected -> twice observed / '
          'digit: expected>observed [matches before | matches target]')
    totals = defaultdict(Counter)
    patterns = Counter()
    for line, row in enumerate(rows, 1):
        before, want, after, again = (row[k] for k in ('before','expected','after','again'))
        assert all(len(x) == 6 and all(0 <= n < 2**20 for n in x)
                   for x in (before,want,after,again))
        mode = row['mode']
        t = totals[mode]
        t['windows'] += 1
        t['total'] += 6
        valid = [c for c in range(6) if before[c] == want[c]]
        t['valid'] += len(valid)
        changed = [c for c in valid if after[c] == again[c] != want[c]]
        assert changed == row['changed']
        t['words'] += len(changed)
        for c in changed:
            report = []
            for j in range(5):
                old, new = digit(want[c], j), digit(after[c], j)
                if old == new:
                    continue
                links = sources(before, c, j, new)
                expected_links = sources(want, c, j, new)
                partner = (c+3)%6
                t['digits'] += 1
                t['match'] += bool(links)
                t['expected_match'] += bool(expected_links)
                t['ambiguous'] += len(links) > 1
                t['paired'] += partner in links
                t['paired_only'] += links == (partner,)
                patterns[c,j,links] += 1
                report.append(f'j{j}: {old:X}>{new:X} [{labels(links)} | {labels(expected_links)}]')
            print(f'{line:2d} {mode:9s} CH{c} {want[c]:05X} -> {after[c]:05X}   '+', '.join(report))
    print('Mode       windows   words/initially correct   initial misses   digits   '
          'matches(before,target)   ambiguous   paired(possible,unique)')
    total = sum(totals.values(), Counter())
    for mode, t in [*totals.items(), ('All',total)]:
        print(f"{mode:10s} {t['windows']:4d} {t['words']:12d}/{t['valid']:<4d} "
              f"{t['total']-t['valid']:16d} {t['digits']:10d} "
              f"{t['match']:10d},{t['expected_match']:<5d} {t['ambiguous']:12d} "
              f"{t['paired']:13d},{t['paired_only']}")
    print('Same-digit matches by destination, using before. A slash means multiple candidates.')
    for (c,j,links),count in sorted(patterns.items()):
        print(f'CH{c} j{j} <- {labels(links):4s} x{count}')
    return rows,total


def addr(c,j):
    return (c//3)*0x4000 + 4*j + c%3


def inject(version, words, ch, j, f, kind):
    # Only a synthetic digital upset. Input K is the actual stress target set.
    # Phase and tone start at zero. ROM bytes in files and the cached model are untouched.
    b = Bench(version)
    for c,word in enumerate(words):
        for i in range(5):
            b.mem[addr(c,i)] = digit(word,i)<<4
    for _ in range(42*ch+7*j+f):
        b.tick()
    if kind == 'N1':
        # Flip U10-14 for this one evaluation, before downstream logic settles.
        original = b.rom
        bank = bytearray(original[10])
        bank[b.readers[10](b.e)] ^= 2
        b.rom = {**original,10:bank}
        b.tick(False)
        b.rom = original
    else:
        b.tick()
        if kind != 'control':
            # Flip the sampled state only. The combinational input was correct.
            b.e[kind] ^= 1
    for _ in range(252):
        b.tick(False)
    changed = []
    for c,word in enumerate(words):
        final = sum((b.mem[addr(c,i)]>>4)<<(4*i) for i in range(5))
        if final != word:
            changed.append(f'CH{c} {word:05X}->{final:05X}')
    return ', '.join(changed) or 'no K change'


def main():
    print('R3 saved evidence, no hardware access. CH0..5, j0 = least significant K digit.')
    print('Count a word only if before was correct and both later reads agree on a wrong value.')
    print('A same-position hex match is a candidate only. Reads are not a trace of SRAM writes.')
    stress,t = classify('20261227-180333-stress.jsonl')
    assert (t['words'],t['digits'],t['match'],t['paired'],t['paired_only']) == (24,25,25,16,15)
    _,r = classify('20261227-180003-retention.jsonl')
    assert (r['words'],r['digits'],r['match'],r['paired']) == (12,13,6,6)
    print('\nFixed and rotating tests differ in stimuli and duration. Do not pool them.')
    print('25/25 is restricted to the fixed stress set. The rotating test has 7/13 unmatched.')
    print('Single-edge counterexamples on ideal ROMs, no host request. Zero initial phase and tone.')
    print('For each case inject separately at the end of f1, f2, f3 and f4. Inspect K one frame later.')
    words = stress[0]['expected']
    assert all(row['expected']==words for row in stress)
    print('Initial K:',*(f'{k:05X}' for k in words))
    for version in ('R3','R3a','R3b','R3c'):
        if version == 'R3b' and not (ROOT/'R3b/pins.json').exists():
            print('R3b comparison skipped (optional reference board absent)')
            continue
        for ch,j,kind in [(2,0,'control'),(2,0,'N1'),(2,0,'STEP1'),(5,3,'GROUP')]:
            outcomes = Counter(inject(version,words,ch,j,f,kind) for f in range(1,5))
            print(f'{version:4s} CH{ch} j{j} {kind:7s}', *(f'{result} x{n}' for result,n in outcomes.items()))
    print('N1 flips U10-14 upstream. STEP1 and GROUP flip a captured bit downstream.')
    print('Injected flips show sufficiency only. No glitch was measured. They are not fault rates.')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    main()
