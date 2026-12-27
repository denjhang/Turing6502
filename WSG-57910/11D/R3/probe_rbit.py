"""S11D R3a: silent bit-pattern test. C6=ACK, C7 observes RBIT, RDATA, U3 Q4 or DQ4."""
from bench_r3 import HERE, R3, low, transport
from datetime import datetime
from hashlib import sha256
from time import monotonic
import argparse
import json


class Tap(R3):
    def ack(self, on):
        # On RBIT the data pin can toggle inside a single ACK window.
        # Qualify only ACK here. Do not use this routine to decode bytes.
        limit = monotonic() + .15
        while monotonic() < limit:
            raw = self.tx(b'\x83' * 19, 19)
            if sum(bool(v & 64) == on for v in raw) >= 16:
                return None
        raise TimeoutError(f'C6 failed to reach {int(on)}')


def run(tx, out):
    rom = next((HERE/'ROM-Inst16-v3').glob('U6_*.bin')).read_bytes()
    if sha256(rom).hexdigest() != 'e417791d3e8ee04f64f8bca4c52998452b401a6ecd1be7ba87da4ac8ef79d75d':
        raise ValueError('Wrong U6')
    p = Tap(tx)
    try:
        p.mute()
        for nib in (0, 15, 5, 10, 0):
            for c in range(6):
                for j,op in enumerate((5,6,1,2,3)):
                    bank = range(46) if j<3 else range(64,118)
                    v = next(k for k in bank if rom[(k<<12)|(op<<8)]>>4 == nib)
                    p.req(c,j,v)
                p.req(c,5,(nib&7)<<4)
            for b in (4,5,6,7):
                p.req(0,7,120+b)
                raw = tx(b'\x83'*4096,4096)
                result = dict(nibble=nib,bit=b,high=sum(v>>7 for v in raw),
                              count=len(raw),ack_high=sum(bool(v&64) for v in raw))
                print(json.dumps(result),file=out,flush=True)
                print(nib,b,round(result['high']/len(raw),3),flush=True)
    finally:
        try:
            if not p.fault:
                p.mute()
                for c in range(6):
                    p.stop_step(c)
        finally:
            tx(low(128 if p.fault else 0),0)


if __name__ == '__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--location',type=int,required=True)
    cli.add_argument('--tap',choices=['RBIT','RDATA','ROM_A4','DQ4'],required=True)
    a=cli.parse_args()
    dest=HERE/'runs'/(datetime.now().strftime('%Y%m%d-%H%M%S-r3a-')+a.tap+'.jsonl')
    print(dest)
    with transport(a.location,fast=True) as tx, dest.open('x') as out:
        run(tx,out)
