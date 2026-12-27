"""Five low-level sine tones from the R4 board, USB PnP capture only."""
import sys, time, argparse
from bench_five import board, HERE, CH, step

sys.path.insert(0,str(HERE.parents[1]/'board/20261223-171814-S11A-Resistor/player'))
from capture import capture

def test(location, volume, revision='R4'):
    notes=[71,58,77,64,81]
    wanted=[step(k) for k in notes]
    with board(location,'tones',revision) as p:
        for c in CH: p.key(c,notes[c])
        p.check('pitch',wanted)
        p.record(dict(stage='parameters',notes=notes,hz=[k*4e6/210/(1<<20) for k in wanted],volume=volume))
        with capture(p.path.with_suffix('.wav')) as pos:
            p.audible=True
            def window(name,channels,duration):
                p.mute()
                time.sleep(.10)
                for c in channels: p.req(c,5,volume)
                s=pos()
                start=time.monotonic()
                n=0
                if name=='rewrite':
                    while time.monotonic()-start<duration:
                        p.req(n%5,5,volume)
                        n+=1
                        time.sleep(.009)
                else: time.sleep(duration)
                t=pos()
                elapsed=time.monotonic()-start
                p.mute()
                p.record(dict(stage='window',name=name,ch=list(channels),start=s,end=t,elapsed=elapsed,rewrites=n))
                if abs(t-s-elapsed)>.075: raise IOError('capture clock stalled')
                p.check('held-'+name,wanted)
            window('silent',[],.70)
            for c in (0,3,1,4,2):
                window(f'solo{c}',[c],.92)
            window('all',CH,2.0)
            window('rewrite',CH,2.0)
            window('end',[],.70)
            p.audible=False
    return p.path

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--r4-location',type=int,required=True)
    ap.add_argument('--volume',type=int,choices=range(1,6),default=2)
    args=ap.parse_args()
    test(args.r4_location,args.volume)
