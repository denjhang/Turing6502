"""Zero-delay verification using addresses and register pins of small_patch."""
import random
from small_patch import *

assert all(old[p]==n for p,n in pins.items() if p.startswith(('U2-','U3-','U5-','U7-','U8-','U9-','U11-','R','C')))
assert nets(9,di)==nets(10,do)
assert nets(12,di)==nets(13,do[:4])+['WE#']+nets(13,do[5:7])+['GND']
assert nets(2,[11,12,13,15,16,17,18,19])==nets(6,do)==nets(3,di)
assert nets(5,di)==nets(6,do[:4])+nets(4,do[:4])
assert nets(1,[11,18,19])==['3V3_CS#','ACK','RDATA']
assert nets(2,[20,22,27])==['3V3_CS#','OE#','WE#']
assert nets(6,[22,24])==['ADD#','3V3_CS#']
assert nets(2,[10,9,8,7,6])==['STEP0','STEP1','A2','A3','A4']
sig={'GND':'0','RBIT':'r','OP0':'((z>>4)&1)','OP1':'(z>>7)'}
for pp,name in [(nets(9,qo),'q'),(nets(12,qo[:7]),'x'),(nets(3,qo),'p'),
                (nets(1,range(4,11)),'d'),(nets(1,range(12,18)),'h'),(nets(6,do),'b')]:
    for i,n in enumerate(pp):
        assert n not in sig
        sig[n]=f'(({name}>>{i})&1)'


def compile_rom(u,fn):
    data=bytes(map(fn,range(1<<19)))
    expr='+'.join(f'({sig[n]}<<{i})' for i,n in enumerate(nets(u,ra)))
    return eval('lambda q,x,p,d,h,b=0,r=0,z=0: data['+expr+']',{'data':data,'__builtins__':{}})


u4,u6,u10,u13=map(compile_rom,(4,6,10,13),(wave,alu,main,ext))
mask=(1<<20)-1


class Model:
    def __init__(self):
        self.q,self.x,self.p=I|S,16,0
        self.t=self.d=self.h=self.edges=0
        self.mem=bytearray((i*173+25)&255 for i in range(24))
        self.k=[self.field(c,4) for c in range(4)]
        self.phase=[self.field(c,0) for c in range(4)]
        self.tone=list(self.mem[20:])
        self.last=self.command=None

    def field(self,c,b):
        return sum(((self.mem[4*i+c]>>b)&15)<<(4*i) for i in range(5))

    def step(self):
        q,x,p,d,h,t=self.q,self.x,self.p,self.d,self.h,self.t
        c,sub=divmod(t%168,42)
        j,f=divmod(sub,7)
        v=h|((d&32)<<1)
        cmd=(d>>2)&7
        active=x&32 and c==d&3
        if x&32:
            assert (d&63,h)==self.command
        if sub==0:
            assert self.field(c,4)==self.k[c] and self.field(c,0)==self.phase[c]
            self.phase[c]=(self.phase[c]+self.k[c])&mask
            if active and v<120:
                if cmd==6:
                    self.k[c]=K[v]
                if cmd<5:
                    m=15<<(cmd*4)
                    self.k[c]=(self.k[c]&~m)|(K[v]&m)
        a=(q&3)|((q>>5)&4)|((x&3)<<3)
        assert a==4*j+c,(t,a,q,x)
        read,drive,wr=not q&64,not q&8,not q&32
        assert (read,drive,wr)==(f in (1,2),f>=4,f==5),(t,q,x)
        n=u10(q,x,p,d,h)
        z=u13(q,x,p,d,h)
        bus=self.mem[a] if read else u6(q,x,p,d,h,z=z) if drive else 0
        w=u4(q,x,p,d,h,b=bus)
        nz=u13(q,x,p,d,h,r=w>>4)
        assert (nz^z)&0x90==0
        y=(nz&111)|((q&32)>>1)
        edge=not q&S and bool(n&S)
        assert edge==(sub==36)
        if edge:
            oldph=(self.phase[c]-self.field_before)&mask
            i=((self.tone[c]&112)<<4)|((oldph>>15&1)<<11)|(oldph>>16)
            assert w&15==base[i]&15 and bus==self.tone[c],(t,w,bus,i,oldph)
            self.edges+=1
        if not q&L and n&L:
            assert read or drive
            self.p=bus
        if wr:
            assert self.last==(a,bus,True)
            if j==5:
                if active and cmd==5:
                    self.tone[c]=v
                expected=self.tone[c]
            else:
                expected=(((self.k[c]>>(4*j))&15)<<4)|((self.phase[c]>>(4*j))&15)
            assert bus==expected,(t,a,bus,expected,x,q,p,d,h)
            self.mem[a]=bus
        if f==6:
            assert self.last==(a,bus,True)
        if sub==41 and c==d&3:
            assert (y&32)==((d&64)>>1)
            self.command=(d&63,h) if y&32 else None
        else:
            assert not (y^x)&32
        self.last=a,bus,drive
        self.q,self.x=n,y
        self.t+=1

    def run(self,ticks):
        for _ in range(ticks):
            if self.t%42==0:
                self.field_before=self.k[self.t//42%4]
            self.step()

    def send(self,c,cmd,v,offset=0,delay=0):
        assert not self.x&32
        self.d=c|(cmd<<2)|((v&64)>>1)
        self.h=v&63
        self.run(3+(offset-self.t-3)%168)
        self.d|=64
        self.run((c*42+41-self.t)%168+1)
        assert self.x&32
        self.run(delay)
        self.d&=63
        self.run((c*42+41-self.t)%168+1)
        assert not self.x&32
        return self.x>>6


def test():
    b=Model()
    rng=random.Random(171)
    for i in range(168):
        c=i%4
        code=rng.randrange(16,120)
        b.send(c,6,code,i,i+168)
        assert b.k[c]==K[code]
        b.send(c,5,i%128,i,167-i)
        assert b.tone[c]==i%128
    for c in range(4):
        for code in range(16,120):
            b.send(c,6,code,code)
            assert b.k[c]==K[code]
        for v in range(128):
            b.send(c,5,v,v)
            assert b.tone[c]==v
        for k in (0x12345,0xfedcb,0x7ffff,0x80000,0xfffff,1,0):
            for j in range(5):
                b.send(c,j,DIGIT_CODES[j][(k>>(4*j))&15])
            assert b.k[c]==k
        for j in range(6):
            got=sum(b.send(c,j if j<5 else 7,120+bit)<<bit for bit in range(8))
            assert got==b.mem[c+4*j],(c,j,got,b.mem[c+4*j])
    b.run(168*256)
    print('ticks, edges',b.t,b.edges)


def startup():
    # CS# high disables U2/U6. REQ is low. Register contents are arbitrary.
    # At digit zero the first read will replace U3. Ignore RDATA.
    max_ticks=0
    for d in (0,1,2,3):
        seen={(I|S,16):0,(I|S,80):0}
        for i in range(32768):
            q,x=divmod(i,128)
            path=[]
            while (q,x) not in seen:
                assert len(path)<450,(d,i,path[-12:])
                path.append((q,x))
                q,x=u10(q,x,0,d,0),(u13(q,x,0,d,0)&111)|((q&32)>>1)
            n=seen[q,x]
            for key in reversed(path):
                n+=1
                seen[key]=n
            max_ticks=max(max_ticks,n)
    print('4 x 32768 states at REQ=0, maximum ticks',max_ticks,flush=True)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    startup()
    test()
