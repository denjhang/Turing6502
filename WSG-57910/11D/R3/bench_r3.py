"""WSG 018 S11D R3 6CH. Explicit --location for real hardware, no EEPROM I/O."""
from pathlib import Path
import argparse
from time import monotonic
from datetime import datetime
from contextlib import contextmanager
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/'11B'))
from bench import transport

def low(value):
    return bytes((0x80, value, 0xff))

def high(value):
    return bytes((0x82, value, 0x3f))

def pack(ch,op,v):
    if not (0 <= ch < 6 and 0 <= v < 128):
        raise ValueError((ch,op,v))
    group = ((5,6,3,4,7) if v & 64 else (5,6,0,1,2)).index(op)
    return 6*group + ch + ((v&64)>>1)

class R3:
    def __init__(self,tx):
        self.tx = tx
        self.count = 0
        self.samples = self.mixed = self.extra = 0
        self.last = None
        self.fault = True
        tx(low(128)+high(0),0)
        self.ack(False)
        tx(low(0),0)
        self.fault = False

    def ack(self,on):
        deadline = monotonic()+0.15
        while monotonic()<deadline:
            # A single C6 or C7 sample can glitch even at idle. Count same-window
            # agreement without repeating the command or changing its payload.
            pins = self.tx(b'\x83'*19,19)
            self.samples+=1
            values = [v>>7 for v in pins if bool(v&64)==on]
            if len(set(v & 192 for v in pins))>1:
                self.mixed+=1
            if len(values)>=16:
                if on:
                    return None
                if max(values.count(0),values.count(1))>=16:
                    return int(values.count(1)>=16)
            self.extra+=1
        raise TimeoutError(f'ACK not {int(on)} C={pins.hex()} last={self.last} transactions={self.count}')

    def req(self,ch,op,v):
        if self.fault:
            raise RuntimeError('handshake failure')
        d = pack(ch,op,v)
        self.last = ch,op,v,d
        self.fault = True
        try:
            self.tx(low(d)+high(v&63)*4+low(d|64),0)
            self.ack(True)
        finally:
            self.tx(low(d),0)
        val = self.ack(False)
        self.count += 1
        self.fault = False
        return val

    def mute(self):
        for ch in range(6):
            self.req(ch,5,0)

    def read(self,ch,j,bits=range(8)):
        if j not in range(6):
            raise ValueError(j)
        return sum(self.req(ch,j if j<5 else 7,(56 if j<3 else 120)+b)<<b for b in bits)

    def pitch(self,ch):
        return sum((self.read(ch,j,range(4,8))>>4)<<(4*j) for j in range(5))

    def key(self,ch,n):
        if n not in range(21,109):
            raise ValueError(n)
        self.req(ch,6,n-21 if n<66 else n-2)

    def stop_step(self,ch):
        # From U6 program, zero the five pitch digits in low-to-high order.
        for j,v in enumerate((3,6,15,82,64)):
            self.req(ch,j,v)

def step(note):
    return round(440*2**((note-69)/12)*252*(1<<20)/4000000)

@contextmanager
def board(location):
    print(datetime.now().astimezone().isoformat(),'WSG018 R3 FT232H loc',location,flush=True)
    with transport(location,fast=True) as tx:
        p = None
        try:
            p = R3(tx)
            yield p
        finally:
            try:
                if p and not p.fault:
                    p.mute()
                    for c in range(6):
                        p.stop_step(c)
                    print('Mute and zero K ACK x6. Total transactions:',p.count,flush=True)
                    print('C windows / nonuniform / polled again:',p.samples,p.mixed,p.extra)
            finally:
                tx(low(128 if not p or p.fault else 0),0)

def probe(p):
    p.mute()
    print('All six mute ACK',flush=True)
    errors=0
    for i,order in enumerate(([0,1,2,3,4,5],[5,4,3,2,1,0])):
        notes=[48,54,60,67,71,77] if i==0 else [91,85,78,64,52,39]
        for c in order:
            p.req(c,5,((c+1) if i==0 else (7-c))<<4)
            p.key(c,notes[c])
        for c in range(6):
            expect=step(notes[c]),((c+1) if i==0 else (7-c))<<4
            result=p.pitch(c),p.read(c,5)
            print(f'#{i+1} ch{c} expected {expect[0]:05X}/{expect[1]:02X} read {result[0]:05X}/{result[1]:02X}',flush=True)
            if result!=expect:
                errors+=1
                print('  no rewrite, reread',[(hex(p.pitch(c)),hex(p.read(c,5))) for _ in range(2)])
    print('First-read mismatches',errors,'/12',flush=True)
    return errors

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--location',type=int,required=True)
    args=a.parse_args()
    with board(args.location) as p:
        errors=probe(p)
    sys.exit(int(bool(errors)))
