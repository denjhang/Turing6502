"""R3 hardware A/B. Same six pitches, FT idle then equal-value volume writes."""
from audio_r3 import capture
from bench_r3 import HERE, board, step
import argparse
import json
import time
from datetime import datetime

def run(location):
    keys=[71,58,77,64,81,67]
    path=HERE/'runs'/datetime.now().strftime('%Y%m%d-%H%M%S-hold.wav')
    path.parent.mkdir(exist_ok=True)
    expected=[step(k) for k in keys]
    data={'keys':keys,'nominal_Hz':[k*4e6/(252*(1<<20)) for k in expected],
          'expected':expected,'windows':[],'level':5}
    print('Expected',expected)
    with board(location) as p:
        p.mute()
        with capture(path) as pos:
            for mode in ['idle','rewrite']:
                for c,k in enumerate(keys):
                    p.key(c,k)
                for c in range(6):
                    p.req(c,5,5)
                start=pos()
                count=0
                t=time.perf_counter()
                while time.perf_counter()-t < 2.5:
                    if mode=='rewrite':
                        p.req(count%6,5,5)
                        count+=1
                    time.sleep(.009)
                elapsed=time.perf_counter()-t
                end=pos()
                p.mute()
                vals=[[p.pitch(c) for c in range(6)] for _ in range(2)]
                data['windows'].append([mode,list(range(6)),start,end])
                data[mode]={'requests':count,'time':elapsed,'recorded':end-start,
                            'capture_ok':abs(elapsed-(end-start))<.06,'K':vals}
                print(mode,data[mode],flush=True)
                time.sleep(.35)
        for c in range(6):
            p.stop_step(c)
        data['mute_and_K']=[(p.read(c,5),p.pitch(c)) for c in range(6)]
        print('Final tone and K',data['mute_and_K'])
        path.with_suffix('.json').write_text(json.dumps(data,indent=2),encoding='utf8')

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--location',type=int,required=True)
    run(a.parse_args().location)
