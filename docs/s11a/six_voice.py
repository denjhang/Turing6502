"""S11D R2 Inst16 -> six voices. Offline only. No programming files or USB."""
from pathlib import Path
import hashlib
import json
import math
import random
import small_patch as r

ROOT = Path(__file__).resolve().parents[2] / 'WSG-57910/11D/R2'
PINS = json.loads((ROOT/'pins.json').read_text(encoding='utf8'))
assert PINS == r.pins
WAVES = json.loads((ROOT/'YM2163/waves.json').read_text(encoding='utf8'))
INST = next((ROOT/'YM2163').glob('U4*.bin')).read_bytes()
assert hashlib.sha256(INST).hexdigest() == 'd578ff2f6b91645f953d097e7b1cd8572ad419602d20239dc2a3030f3b8871e7'
CHANGE = {'U2-1':'GROUP', 'U10-1':'GROUP', 'U4-3':'STEP1', 'U4-2':'N1',
          'U4-30':'GROUP', 'U4-19':'N_GROUP', 'U12-18':'N_GROUP', 'U12-19':'GROUP'}
pins = {**PINS, **CHANGE}
assert [PINS[k] for k in CHANGE] == ['GND','RDATA','GND','GND','GND','NC','GND','NC']
assert all(pins['U2-'+str(i)] == 'GND' for i in (2,3,4,5,21,23,24,25,26))
assert [pins['U2-'+str(i)] for i in (10,9,8,7,6,1)] == ['STEP0','STEP1','A2','A3','A4','GROUP']
assert [pins['U12-'+str(i)] for i in r.di] == ['NX0','NX1','NX2','NX3','WE#','NX5','NX6','N_GROUP']
assert [pins['U12-'+str(i)] for i in r.qo] == ['A3','A4','CY','P15','END#','ACK','RDATA','GROUP']
assert [pins['U4-'+str(i)] for i in r.do] == ['WAVE0','WAVE1','WAVE2','WAVE3','RBIT','N_GROUP','NC','NC']
assert [pins['U4-'+str(i)] for i in r.ra[15:]] == ['STEP1','N1','GROUP','GND']
assert pins['U10-1']=='GROUP' and pins['U10-14']==pins['U9-4']=='N1'
I,R,V,W,L,S = r.I,r.R,r.V,r.W,r.L,r.S


def wave(a):
    # Last local voice 2 (10b) -> 0 (00b) toggles group on the same MCLK edge.
    toggle = ((a >> 15) & 3) == 1
    return (INST[a & 32767] & 31) | ((((a >> 17) & 1) ^ toggle) << 5)


def decode(d):
    # D0..4 = operation group * 6 + target. D5 is also parameter bit 6.
    op, target = divmod(d & 31, 6)
    return target, ((5,6,3,4,7,8) if d & 32 else (5,6,0,1,2,8))[op]


class Study:
    def __init__(self, bits):
        self.bits = bits
        self.mask = (1 << bits)-1
        self.last = bits//4
        self.period = (self.last+1)*7
        self.frame = 6*self.period
        self.fs = 4e6/self.frame
        self.codes = [None]*128
        self.lookup = {}
        # Give each half of D5 a complete digit alphabet for its operations.
        for bank, keys, digits in [(0,range(21,66),range(3)), (64,range(66,109),range(3,self.last))]:
            words = [round(self.hz(i)*(1<<bits)/self.fs) for i in keys]
            missing = {j:sorted(set(range(16))-{k>>(4*j)&15 for k in words}) for j in digits}
            for i in range(max(map(len,missing.values()))):
                words.append(sum(v[i]<<(4*j) for j,v in missing.items() if i<len(v)))
            assert len(words)<=56
            self.codes[bank:bank+len(words)] = words
            for j in digits:
                for nib in range(16):
                    self.lookup[j,nib] = bank+next(i for i,k in enumerate(words) if k>>(4*j)&15==nib)
        self.images = [bytes(map(fn,range(524288))) for fn in (wave,self.alu,self.main,self.ext)]
        if bits == 20:
            assert self.images[3] == next((ROOT/'ROM').glob('U13*.bin')).read_bytes()
        self.u4,self.u6,self.u10,self.u13 = self.images
        self.rng = random.Random(604)
        self.mem = bytearray(self.rng.randrange(256) for _ in range(64))
        self.k = [self.word(c,4) for c in range(6)]
        self.ph = [self.word(c,0) for c in range(6)]
        self.tone = [self.mem[self.addr(c,self.last)] for c in range(6)]
        self.q,self.x,self.p=I|S,16,0
        self.t=self.d=self.h=self.edges=self.commands=0
        self.prev=None
        self.edge_time=None

    @staticmethod
    def hz(i):
        return 440*2**((i-69)/12)

    @staticmethod
    def addr(c,j):
        return (c//3)*32 + 4*j + c%3

    def word(self,c,shift):
        return sum(((self.mem[self.addr(c,j)]>>shift)&15)<<(4*j) for j in range(self.last))

    def alu(self,a):
        p,op,cy,v=a&255,(a>>8)&7,(a>>11)&1,a>>12
        if op==7:
            return p if cy else v
        k=p>>4
        j=(op&3)-1+(0 if op&4 else 2)
        if op&3 and self.codes[v] is not None:
            k=(self.codes[v]>>(4*j))&15
        return (k<<4)|((p+(p>>4)+cy)&15)

    def main(self,a):
        q=a&255
        ch=q&3
        idx=((a>>13)&6)|(q>>7)
        target,cmd=decode(a>>8)
        match=target==ch+3*(a>>18)
        hit=bool(a&131072) and match
        end=idx==self.last
        if idx>self.last or ch==3:
            return I
        if not a&65536:
            return I|(S if end or idx==0 else 0)|((ch+1)%3 if end else ch)|((0 if end else 1-(idx&1))<<7)
        s=q&124
        first=S if idx<2 else 0
        tag=S if end else first
        if s==I|first:
            n=R|first
        elif s==R|first:
            n=R|L|tag
        elif s==R|L|tag:
            n=I|tag|(0 if end and hit and cmd==5 else L)
        elif s in (I|L|tag,I|S):
            update=hit and (cmd==5 if end else cmd in (idx,6))
            n=V|tag|(0 if update else L)
        elif s in (V|tag,V|tag|L):
            n=s&~32
        elif s in (W|tag,W|tag|L):
            n=(V|tag|(L if match else 0)) if end else s|32
        else:
            n=I|first
        return n|ch|(q&128)

    def ext(self,a):
        if self.bits==20:
            return r.ext(a)
        idx=(a>>10)&7
        if idx==4:
            return r.ext(a+1024)
        if idx>=5:
            return 0
        z=r.ext(a)
        if idx==2 and not a&8192:
            z=(z&~8)|(a&8)  # P11
        if idx==3 and not a&8192:
            z=(z&~8)|((a>>6)&8)
        return z

    def group_inputs(self,q,x,n):
        return ((q&2)<<14)|((n&2)<<15)|((x&128)<<10)

    def step(self):
        t,q,x,p,d,h=self.t,self.q,self.x,self.p,self.d,self.h
        c,sub=divmod(t%self.frame,self.period)
        j,f=divmod(sub,7)
        target,op=decode(d)
        active=bool(x&32) and target==c
        v=h|((d&32)<<1)
        if sub==0:
            assert self.word(c,4)==self.k[c] and self.word(c,0)==self.ph[c]
            self.oldph,self.oldk=self.ph[c],self.k[c]
            self.ph[c]=(self.ph[c]+self.k[c])&self.mask
            if active and self.codes[v] is not None:
                if op==6:
                    self.k[c]=self.codes[v]
                if op<self.last:
                    m=15<<(op*4)
                    self.k[c]=(self.k[c]&~m)|(self.codes[v]&m)
        addr=(q&3)|((q>>5)&4)|((x&3)<<3)|((x>>2)&32)
        assert addr==self.addr(c,j),(t,addr,c,j,q,x)
        rd,drive,wr=not q&64,not q&8,not q&32
        assert (rd,drive,wr)==(f in (1,2),f>=4,f==5)
        n=self.u10[q|((d&63)<<8)|((x&3)<<14)|((x&16)<<12)|((x&32)<<12)|((x&128)<<11)]
        az=p|((x&12)<<6)|((q&128)<<3)|((x&3)<<11)|((x&112)<<9)|((q&16)<<12)|((d&64)<<12)
        z=self.u13[az]
        alu=p|((z&16)<<4)|((z&128)<<2)|((q&4)<<8)|((x&4)<<9)|(v<<12)
        bus=self.mem[addr] if rd else self.u6[alu] if drive else 0
        aw=p|((bus&112)<<4)|((x&8)<<8)|((h&7)<<12)|self.group_inputs(q,x,n)
        w=self.u4[aw]
        nz=self.u13[az|((w&16)<<13)]
        assert (z^nz)&0x90==0
        y=(nz&111)|((q&32)>>1)|((w&32)<<2)
        edge=not q&S and bool(n&S)
        assert edge==(sub==self.last*7+1)
        if edge:
            if self.edge_time is not None:
                assert t-self.edge_time==self.period
            self.edge_time=t
            slot=((self.tone[c]>>4)&7)+8*(self.oldk>>(self.bits-1))
            pos=self.oldph>>(self.bits-5)
            if slot>=8:
                pos=(-pos)%32
            assert w&15==WAVES[slot]['levels'][pos] and bus==self.tone[c],(t,c,slot,pos,w,bus)
            self.edges+=1
        if not q&L and n&L:
            assert rd or drive
            self.p=bus
        if wr:
            assert self.prev==(addr,bus,True)
            if j==self.last and active and op==5:
                self.tone[c]=v
            expected=self.tone[c] if j==self.last else (((self.k[c]>>(4*j))&15)<<4)|((self.ph[c]>>(4*j))&15)
            assert bus==expected,(t,c,j,bus,expected)
            self.mem[addr]=bus
        if f==6:
            assert self.prev==(addr,bus,True)
        if sub==self.period-1 and c==target:
            assert (y&32)==((d&64)>>1)
        else:
            assert not (y^x)&32
        self.prev=addr,bus,drive
        self.q,self.x=n,y
        self.t+=1

    def run(self,ticks):
        for _ in range(ticks):
            self.step()

    def send(self,c,op,v,offset=None,delay=0):
        assert not self.x&32
        bank=v>>6
        group=((5,6,3,4,7) if bank else (5,6,0,1,2)).index(op)
        self.d=6*group+c+32*bank
        self.h=v&63
        assert decode(self.d)==(c,op)
        if offset is None:
            offset=self.rng.randrange(self.frame)
        self.run(3+(offset-self.t-3)%self.frame)
        self.d|=64
        self.run(((c+1)*self.period-1-self.t)%self.frame+1)
        assert self.x&32
        self.run(delay)
        self.d&=63
        self.run(((c+1)*self.period-1-self.t)%self.frame+1)
        assert not self.x&32
        self.commands+=1
        return self.x>>6&1

    def startup(self):
        """REQ low, D0..5 low, U3 zero and floating data treated as zero."""
        # Do not require a particular voice at power-up. Reach one legal slot start.
        seen={(I|S|c,16|b):0 for c in range(3) for b in (0,64,128,192)}
        for state in range(65536):
            q,x=divmod(state,256)
            path=[]
            while (q,x) not in seen:
                assert len(path)<600,(q,x,path[-8:])
                path.append((q,x))
                n=self.u10[q|((x&3)<<14)|((x&48)<<12)|((x&128)<<11)]
                z=self.u13[((x&12)<<6)|((q&128)<<3)|((x&3)<<11)|((x&112)<<9)|((q&16)<<12)]
                w=self.u4[((x&8)<<8)|self.group_inputs(q,x,n)]
                q,x=n,(z&111)|((q&32)>>1)|((w&32)<<2)
            ticks=seen[q,x]
            for k in reversed(path):
                ticks+=1
                seen[k]=ticks
        print('Idle startup',len(seen),'states, max',max(seen.values()),'ticks')

    def test(self):
        self.startup()
        before=self.mem.copy()
        used={self.addr(c,j) for c in range(6) for j in range(self.last+1)}
        assert len(used)==6*(self.last+1)
        for i in range(self.frame):
            self.send(i%6,5,i%128,i,delay=i+self.frame)
        for c in range(6):
            for key in range(21,109):
                code=key-21 if key<66 else key-66+64
                self.send(c,6,code)
                assert self.k[c]==round(self.hz(key)*(1<<self.bits)/self.fs)
            for v in range(128):
                self.send(c,5,v)
                assert self.tone[c]==v
            for k in [1,self.mask,1<<(self.bits-1),self.rng.getrandbits(self.bits),0]:
                for j in range(self.last):
                    self.send(c,j,self.lookup[j,k>>(4*j)&15])
                assert self.k[c]==k
            for j in range(self.last+1):
                op=j if j<self.last else 7
                high=64 if op>=3 else 0
                val=sum(self.send(c,op,high+56+b)<<b for b in range(8))
                assert val==self.mem[self.addr(c,j)],(c,j,val,self.mem[self.addr(c,j)])
        assert all(before[i]==x for i,x in enumerate(self.mem) if i not in used)
        cents=[abs(1200*math.log2(round(self.hz(i)*(1<<self.bits)/self.fs)*self.fs/(1<<self.bits)/self.hz(i))) for i in range(21,109)]
        print(self.bits,self.fs,'Hz',len(used),'bytes',self.commands,'requests',self.t,'ticks',self.edges,'latches',max(cents),'cents')
        print('Changed ROMs vs R2', [u for u,b in zip((4,6,10,13),(self.u4,self.u6,self.u10,self.u13)) if b!=(INST if u==4 else next((ROOT/'ROM').glob(f'U{u}_*.bin')).read_bytes())])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    for n in (20,16):
        Study(n).test()
