"""Six independent test frequencies, only from WSG 018 hardware. USB PnP line capture."""
from bench_r3 import HERE, board, step
from datetime import datetime
import argparse
import json
import sys
import time

sys.path.insert(0,str(HERE.parents[1]/'board/20261223-171814-S11A-Resistor/player'))
from capture import capture

def run(location):
    path=HERE/'runs'/datetime.now().strftime('%Y%m%d-%H%M%S-tones.wav')
    path.parent.mkdir(exist_ok=True)
    keys=[71,58,77,64,81,67]
    level=5
    data={'keys':keys,'level':level,'nominal_Hz':[step(k)*4e6/(252*(1<<20)) for k in keys],'windows':[]}
    with board(location) as p:
        p.mute()
        for c in range(6):
            p.key(c,keys[c])
        for c,k in enumerate(keys):
            vals=[p.pitch(c) for _ in range(5)]
            print(c,step(k),vals,flush=True)
            data[str(c)]=vals
            if vals.count(step(k))<3:
                raise IOError(('pitch unstable',c,step(k),vals))
        with capture(path) as pos:
            def hold(label,channels,duration):
                p.mute()
                time.sleep(.10)
                for c in channels:
                    p.req(c,5,level)
                start=pos()
                print(label,round(start,3),flush=True)
                time.sleep(duration)
                data['windows'].append([label,channels,start,pos()])
                p.mute()
            hold('silent',[],.65)
            for c in [0,3,1,4,2,5]:
                hold('solo'+str(c),[c],1.12)
            hold('all',list(range(6)),2.5)
            hold('end',[],.5)
        data['after']=[[p.pitch(c) for _ in range(3)] for c in range(6)]
        data['muted']=[p.read(c,5) for c in range(6)]
        print('final K',data['after'],'volume',data['muted'])
        path.with_suffix('.json').write_text(json.dumps(data,indent=2),encoding='utf8')

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--location',type=int,required=True)
    run(a.parse_args().location)
