"""R4 only, gates closed. Select parked phases that give the same W=8 in every time slot."""
import argparse
import json
import time

from bench_five import HERE, CH, board, step
from tones_five import capture
from zero_volume import SETS

# U4 sees the upper phase digit from before the addition. With K=0 it is static.
def phase(p, c):
    return ((p.read(c,4)&15)<<1) | ((p.read(c,3)>>3)&1)


def park(p, waves):
    selected=[]
    for c in CH:
        for i in range(24):
            pos=phase(p,c)
            slot=next((w for w in range(8) if waves[w]['levels'][pos]==8),None)
            if slot is not None and phase(p,c)==pos:
                selected.append(slot<<4)
                break
            p.key(c,71)
            time.sleep(.0003*i)
            p.stop_step(c)
        else:
            raise IOError(f'Cannot reach midpoint on CH{c}')
    return selected


def run(location):
    waves=json.loads((HERE.parent/'R2/YM2163/Inst16_v3/waves.json').read_bytes())
    with board(location,'park') as p:
        p.record(dict(stage='params',sets=SETS,volume=0,clock=4000000,ticks=210))
        with capture(p.path.with_suffix('.wav')) as pos:
            def window(name, ks, tones):
                for c in CH:
                    p.req(c,5,tones[c])
                p.check('before',ks,tones,mode=name)
                positions=None
                if not any(ks):
                    positions=[phase(p,c) for c in CH]
                    points=[waves[tones[c]>>4]['levels'][positions[c]] for c in CH]
                    p.record(dict(stage='static',mode=name,pos=positions,points=points,tones=tones))
                    if name=='mid' and points != [8]*5:
                        raise IOError('Midpoint mismatch')
                start,wall=pos(),time.monotonic()
                time.sleep(1.55)
                end=pos()
                if abs(end-start-(time.monotonic()-wall))>.075:
                    raise IOError('Capture clock')
                p.record(dict(stage='window',name=name,start=start,end=end))
                p.check('after',ks,tones,mode=name)
                if positions is not None and positions!=[phase(p,c) for c in CH]:
                    raise IOError('Phase did not stay parked')

            for notes in SETS.values():
                p.mute()
                for c in CH:
                    p.key(c,notes[c])
                window('run',[step(k) for k in notes],[0]*5)
                for c in CH:
                    p.stop_step(c)
                selected=park(p,waves)
                window('frozen',[0]*5,[0]*5)
                window('mid',[0]*5,selected)
                window('frozen',[0]*5,[0]*5)
                window('mid',[0]*5,selected)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--r4-location',type=int,required=True)
    run(parser.parse_args().r4_location)
