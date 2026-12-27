"""Silent, bounded R3-only pitch retention test. Requires an idle FT232H."""
from bench_r3 import board, step, HERE, high, low
from datetime import datetime
import argparse, time, json


def run(p, log):
    p.mute()
    for c in range(6):
        p.stop_step(c)
    notes = [71, 58, 77, 64, 81, 67]
    for i in range(9):
        for mode in (('idle', 'tone', 'pins') if i % 2 == 0 else ('pins', 'tone', 'idle')):
            keys = notes[i%6:] + notes[:i%6]
            for c, n in enumerate(keys):
                p.key(c, n)
            expected = list(map(step, keys))
            def read():
                return [p.pitch(c) for c in range(6)]
            before = read()
            start = time.monotonic()
            loops = 0
            while time.monotonic()-start < .6:
                if mode == 'idle':
                    time.sleep(.6)
                elif mode == 'tone':
                    p.req(loops%6,5,((loops//6)%8)<<4)
                else:
                    # Change only the data pins with REQ held low.
                    p.tx(high((loops*37)&63),0)
                    time.sleep(.001)
                loops += 1
            duration = time.monotonic()-start
            after = read()
            again = read()
            stable = [c for c in range(6) if before[c]==expected[c] and after[c]!=expected[c] and after[c]==again[c]]
            row = dict(i=i,mode=mode,loops=loops,seconds=duration,expected=expected,
                       before=before,after=after,again=again,changed=stable)
            print(json.dumps(row), file=log, flush=True)
            print(i,mode,loops,'initial',sum(x!=y for x,y in zip(before,expected)),
                  'changed',stable,'repeat differences',sum(x!=y for x,y in zip(after,again)),flush=True)
    p.mute()
    for c in range(6):
        p.stop_step(c)
    print('End K and tone',[(p.pitch(c),p.read(c,5)) for c in range(6)])


def stress(p, log):
    """Repeat the 20261227-180333 no-REQ bus control with readback."""
    p.mute()
    keys=[64,81,67,71,58,77]
    expected=list(map(step,keys))
    for i in range(9):
        for mode,mask in [('constant',0),('C0-2',7),('C3-5',56),('D0-4',31),('D5',32)]:
            for c,k in enumerate(keys):
                p.key(c,k)
            before=[p.pitch(c) for c in range(6)]
            p.tx(low(0)+high(0),0)
            fn=low if mode.startswith('D') else high
            block=(fn(mask)+fn(0))*500
            start=time.monotonic()
            for _ in range(240):
                p.tx(block,0)
            p.tx(b'\x83',1)
            duration=time.monotonic()-start
            after=[p.pitch(c) for c in range(6)]
            again=[p.pitch(c) for c in range(6)]
            bad=[c for c in range(6) if before[c]==expected[c] and
                 after[c]!=expected[c] and after[c]==again[c]]
            print(i,mode,round(duration,4),bad,flush=True)
            print(json.dumps(dict(mode=mode,before=before,expected=expected,after=after,
                                  again=again,changed=bad,seconds=duration)),file=log,flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--location',type=int,required=True)
    cli.add_argument('--stress',action='store_true')
    args=cli.parse_args()
    dest=HERE/'runs'/(datetime.now().strftime('%Y%m%d-%H%M%S')+('-stress' if args.stress else '-retention')+'.jsonl')
    print(dest,flush=True)
    with board(args.location) as p, dest.open('x') as log:
        (stress if args.stress else run)(p,log)
