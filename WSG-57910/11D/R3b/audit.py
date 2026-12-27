"""Offline DIP net and bitstream replay. Never accesses FTDI, never imports the builders."""
import json
from pathlib import Path
from hashlib import sha256
from functools import lru_cache

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/'R3'
PATCH = OLD/'R3a-candidate'
RA = [12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30,1]
RO = [13,14,15,17,18,19,20,21]
SA = [10,9,8,7,6,5,4,3,25,24,21,23,2,26,1]
SD = [11,12,13,15,16,17,18,19]
D = [3,4,7,8,13,14,17,18]
Q = [2,5,6,9,12,15,16,19]
PATTERNS = [(0,[3,6,15,82,64]),(15,[9,2,13,80,117]),(5,[1,45,19,64,107]),
            (10,[22,7,6,73,112]),(0,[3,6,15,82,64])]

@lru_cache(None)
def inputs(rev):
    path = {'R3':OLD/'pins.json','R3a':PATCH/'candidate-pins.json','R3b':HERE/'pins.json'}[rev]
    pins = json.loads(path.read_bytes())
    rom = {}
    for u in (4,6,10,13):
        base = OLD/'ROM-Inst16-v3' if u!=13 else OLD.parent/'R2/ROM'
        if rev=='R3a' and u in (4,13):
            base = PATCH
        if rev=='R3b':
            base = HERE/'ROM'
        file, = base.glob(f'U{u}_*.bin')
        rom[u] = file.read_bytes()
        assert len(rom[u]) == 524288
    # RBIT cannot affect the ALU opcode in the settled truth table.
    z=rom[13]
    assert all(not ((z[i]^z[i|131072]) & 0x90) for i in range(len(z)) if not i&131072)
    return pins,rom

class Bench:
    def __init__(self,rev,fault=None,fill=0):
        pins,self.rom=inputs(rev)
        self.pins=pins.copy()
        if fault:
            k,v=fault
            self.pins[k]=['GND','+5V'][v]
        self.b=rev=='R3b'
        self.mem=bytearray(32768)
        self.t=0
        self.fill=fill
        self.strobes=[]
        self.e={'GND':0,'+5V':1,'RBIT':0}
        self.readers={}
        self.drivers={}
        def read(u,pp):
            names=[self.pins[f'U{u}-{i}'] for i in pp]
            return eval('lambda e: '+'|'.join(f'(e[{n!r}]<<{i})' for i,n in enumerate(names)))
        def drive(u,pp):
            names=[self.pins[f'U{u}-{i}'] for i in pp]
            return [dict((n,(v>>i)&1) for i,n in enumerate(names) if n!='NC') for v in range(256)]
        for u in self.rom:
            self.readers[u]=read(u,RA)
            self.drivers[u]=drive(u,RO)
            assert self.pins[f'U{u}-31']=='+5V'
            if u!=6:
                assert self.pins[f'U{u}-22']==self.pins[f'U{u}-24']=='GND'
        self.sa=read(2,SA)
        self.output=drive(2,SD)
        assert all(pins[f'U2-{i}']==pins[f'U6-{j}'] for i,j in zip(SD,RO))
        self.control=read(2,[20,22,27])
        self.enable=read(6,[22,24])
        self.host=drive(1,range(4,12)),drive(1,range(12,18))
        self.ret=read(1,[18,19])
        for u in (3,5,9,12,14) if self.b else (3,5,9,12):
            self.readers[u]=read(u,D)
            self.drivers[u]=drive(u,Q)
            self.e.update(self.drivers[u][{9:104 if self.b else 108,12:16}.get(u,0)])
            assert self.pins[f'U{u}-1']=='GND'
            assert self.pins[f'U{u}-11']=={3:'CLK',5:'STEP2',14:'END#'}.get(u,'MCLK')
        self.hostset(0,0)
    def hostset(self,d,h):
        self.e.update(self.host[0][d])
        self.e.update(self.host[1][h])
    def tick(self,check=True):
        e,rd,dr,r=self.e,self.readers,self.drivers,self.rom
        a=self.sa(e)
        ce,oe,we=[(self.control(e)>>i)&1 for i in range(3)]
        ram=not (ce or oe) and we
        alu=not self.enable(e)
        assert not (ram and alu)
        e.update(dr[10][r[10][rd[10](e)]])
        e.update(dr[13][r[13][rd[13](e)]])
        bus=self.mem[a] if ram else r[6][rd[6](e)] if alu else self.fill
        e.update(self.output[bus])
        e.update(dr[4][r[4][rd[4](e)]])
        e.update(dr[13][r[13][rd[13](e)]])
        if not ce and not we:
            self.mem[a]=bus
        q,x=rd[9](e),rd[12](e)
        clk=not e['CLK'] and q&16
        strobe=not e['STEP2'] and q&4
        if check:
            c,s=divmod(self.t%252,42)
            j,f=divmod(s,7)
            assert a==16384*(c//3)+4*j+c%3,(self.t,a,c,j,f)
            assert (bool(ram),alu,not we)==(f in (1,2),f>=4,f==5),(self.t,ram,alu,we)
            assert bool(strobe)==(s==36),(self.t,q,x)
            if clk: assert ram or alu
        if strobe:
            self.strobes.append((self.t,rd[5](e)))
        if clk: e.update(dr[3][rd[3](e)])
        if self.b and not e['END#'] and x&16:
            e.update(dr[14][rd[14](e)])
        e.update(dr[9][q])
        e.update(dr[12][x])
        self.t+=1
        return bus if ram or alu else None
    def tx(self,c,g,v,check=True):
        d=g*6+c+((v&64)>>1)
        self.hostset(d,v&63)
        for _ in range(5): self.tick(check)
        for req in (1,0):
            self.hostset(d+64*req,v&63)
            for _ in range(540):
                self.tick(check)
                if self.ret(self.e)&1==req: break
            else: raise TimeoutError((c,g,v,req))
        return self.ret(self.e)>>1

def run(rev):
    b=Bench(rev)
    print(rev,'U4/6/10/13 SHA256',*[sha256(r).hexdigest() for r in b.rom.values()])
    for n,values in PATTERNS:
        for c in range(6):
            for j,v in enumerate(values): b.tx(c,2+j%3,v)
            b.tx(c,0,(n&7)<<4)
        driven = [b.tick() for _ in range(252)]
        seen = [v>>4&1 for v in driven if v is not None]
        assert len(seen)==180 and sum(seen)==(n&1)*180
        for c in range(6):
            for j in range(6):
                addr=(c//3)*16384+4*j+c%3
                expected=n if j<5 else n&7
                assert b.mem[addr]>>4==expected
                got=sum(b.tx(c,2+j%3, (56 if j<3 else 120)+k)<<k for k in range(4,8))
                assert got==expected*16,(rev,c,j,n,got)
        print(f'  {n:X} DQ4 driven high={sum(seen)}/180, 36 nibbles OK')
    for c,k in enumerate((64,81,67,71,58,77)):
        b.tx(c,1,k-21 if k<66 else k-2)
        b.tx(c,0,16*c+15-c)
        a=c//3*16384+c%3
        assert sum((b.mem[a+4*j]>>4)<<(4*j) for j in range(5))==round(440*2**((k-69)/12)*252*2**20/4000000)
    b.strobes.clear()
    for i in range(252*64): b.tick()
    for c in range(6):
        samples=[v for t,v in b.strobes if (t//42)%6==c]
        assert len(samples)==64 and len(set(samples))>1 and all(v&15==15-c for v in samples)
    print('  Six distinct keys, volume and changing wave samples OK, ticks',b.t)

def inject(rev,fault,fill=0):
    acks=stored=returns=0
    for c in range(6):
        b=Bench(rev,fault,fill)
        try:
            b.tx(c,0,16,False)
            acks+=1
            stored+=bool(b.mem[16384*(c//3)+c%3+20]&16)
            returns+=b.tx(c,4,124,False)
        except TimeoutError: pass
    print(rev,fault,'floating assumption',fill,'ACK/stored/read1 out of 6',acks,stored,returns)

if __name__=='__main__':
    if not __debug__: raise RuntimeError('Assertions required')
    for rev in ('R3','R3a','R3b'):
        run(rev)
    for rev in ('R3a','R3b'):
        for fault in (None,('U10-30',0),('U6-22',1),('U2-20',1),('U4-1',0),('U4-1',1),('U4-2',0),('U4-2',1)):
            inject(rev,fault)
        inject(rev,('U6-22',1),255)
