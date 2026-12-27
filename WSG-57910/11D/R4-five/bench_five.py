"""R4 only, R3c wiring. Resets five voices. No EEPROM or flash writes."""
from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import argparse, json, sys, time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'R3c'))
from check_board import guard, low, high, R3, transport, STRESS

CH = range(5)
KEYS = (64,81,67,71,58)
def step(n):
    return round(440*2**((n-69)/12)*210*(1<<20)/4000000)

def check_tables():
    for u,h in [(6,'e419ceb9530057c5a73f84427803bc6d8c15881b6c55ac7496b2f3cc77fc9018'),
                (10,'903ad133b80fa1e522df1112085fde0de16c8597a9dfc9b2fcc91a3f858c083d')]:
        path,=(HERE/'candidate').glob(f'U{u}_*.bin')
        if sha256(path.read_bytes()).hexdigest()!=h:
            raise ValueError(path)
    w=json.loads((HERE/'candidate/words.json').read_bytes())
    for n in range(21,109):
        if w[n-21 if n<66 else n-2]!=step(n):
            raise ValueError(n)
    return [[next(i for i,v in enumerate(w) if v>=0 and (i>=64)==(j>=3) and (v>>(4*j)&15)==d)
             for d in range(16)] for j in range(5)]

class Five(R3):
    audible=False
    def req(self,ch,op,v):
        if ch not in CH or (op==5 and (v&15) and not self.audible):
            raise ValueError((ch,op,v))
        if op==6 and not (0<=v<=45 or 64<=v<=118):
            raise ValueError(v)
        return super().req(ch,op,v)
    def mute(self):
        for c in CH:
            self.req(c,5,0)
    def stop_step(self,ch):
        for j,a in enumerate(self.codes):
            self.req(ch,j,a[0])
    def reset(self):
        self.mute()
        for c in CH:
            self.stop_step(c)
    def check(self,name,expected,tones=None,**info):
        target=[(k,t) for k,t in zip(expected,tones if tones is not None else [0]*5,strict=True)]
        got=[[(self.pitch(c),self.read(c,5)) for c in CH] for _ in range(2)]
        self.record(dict(stage=name,expected=target,reads=got,**info))
        if any(row!=target for row in got):
            raise IOError(name+' '+' '.join(f'pass{i+1} CH{c} {row[c][0]:05X}/{row[c][1]:02X} wanted {target[c][0]:05X}/{target[c][1]:02X}'
                for i,row in enumerate(got) for c in CH if row[c]!=target[c]))

@contextmanager
def board(location,label='silent',revision='R4'):
    codes=check_tables()
    stamp=datetime.now().strftime('%Y%m%d-%H%M%S')
    path=HERE/'runs'/f'{stamp}-{revision.lower()}-{label}.jsonl'
    path.parent.mkdir(exist_ok=True)
    print(path,flush=True)
    with path.open('x',encoding='utf8') as log:
        def record(row):
            print(json.dumps(row),file=log,flush=True)
            print(row,flush=True)
        record(dict(start=datetime.now().astimezone().isoformat(),location=location,board=revision,test=label))
        try:
            with transport(location,fast=True) as tx:
                p=None
                cleared=False
                test_error=None
                try:
                    guard(tx,record)
                    p=Five(tx)
                    p.record,p.codes,p.path=record,codes,path
                    p.reset()
                    yield p
                except BaseException as exc:
                    test_error=exc
                    raise
                finally:
                    try:
                        if p and not p.fault:
                            p.reset()
                            p.check('zero-final',[0]*5)
                            cleared=True
                    except Exception as exc:
                        record(dict(stage='cleanup-error',message=str(exc)))
                        if test_error is None:
                            raise
                    finally:
                        tx(low(0 if cleared else 128),0)
                        record(dict(stage='shutdown',clear_ack=bool(p and not p.fault),
                                    zero_verified=cleared,cs_disabled=not cleared,
                                    transactions=p.count if p else 0))
        except Exception as exc:
            record(dict(error=str(exc)))
            raise
        record(dict(stage='complete'))

def run(location,rounds,stress):
    with board(location) as p:
        for v in (0,16,0):
            for c in CH: p.req(c,5,v)
            got=[p.read(c,5) for c in CH]
            p.record(dict(stage='tone',expected=v,actual=got))
            if got!=[v]*5: raise IOError('tone')
        for i in range(rounds):
            want=[sum((1+(c+i+4*j)%15)<<(4*j) for j in range(5)) for c in CH]
            for c in CH:
                for j,a in enumerate(p.codes):
                    p.req(c,j,a[(want[c]>>(4*j))&15])
            p.check('markers',want,iteration=i)
            for mode,mask in (STRESS if stress else [('idle',0)]):
                for c in CH: p.key(c,KEYS[c])
                want=list(map(step,KEYS))
                p.check(mode+'-before',want,iteration=i)
                start=time.monotonic()
                if stress:
                    p.tx(low(0)+high(0),0)
                    fn=low if mode.startswith('D') else high
                    block=(fn(mask)+fn(0))*500
                    for _ in range(240): p.tx(block,0)
                    p.tx(b'\x83',1)
                else:
                    time.sleep(.5)
                p.check(mode+'-after',want,iteration=i,seconds=time.monotonic()-start)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--r4-location',type=int,required=True)
    ap.add_argument('--stress',action='store_true')
    ap.add_argument('--rounds',type=int,choices=range(1,10),default=1)
    a=ap.parse_args()
    run(a.r4_location,a.rounds,a.stress)
