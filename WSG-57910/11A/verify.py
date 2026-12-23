"""Offline only. Native Protel nets, actual ROM images and FT232H byte stream."""
import csv,json,random,re
from hashlib import sha256
from build import BASE as B, path
import host as h

def read(n):return json.loads((B/n).read_text(encoding='utf-8-sig'))
nets={}
for block in re.findall(r'\(\n([^)]*)\)',(B/'WSG_017_S11A.net').read_text(encoding='utf-8-sig')):
    name,*pp=block.split()
    assert len(pp)>=2
    for p in pp:
        assert p not in nets
        nets[p]=name
pins=read('pins.json')
assert nets=={p:n for p,n in pins.items() if n!='NC'}
j=read('WSG_017_S11A.json')
for i,s in enumerate(j['schematics'],1):
    assert 'S11A' in s['title']
    assert s['dataStr']==read(f'0{i}/sheet.json')
old=read('../9C/pins.json')
diff={p:n for p,n in pins.items() if old.get(p)!=n}
assert all(p.split('-')[0] in ('U1','U2','U4','U6','U10','U12','U13','C10','C11') for p in diff)
print('017 S11A native sheets match, pins',len(pins),'connected',len(nets),'nets',len(set(nets.values())))
print('old pin changes',len(set(diff)&set(old)),'new pins',len(set(diff)-set(old)))
with (B/'S9C-S11A.csv').open('w',encoding='utf-8-sig',newline='') as f:
    out=csv.writer(f)
    out.writerow(['端点','S9C','S11A','同网端点，任选可用孔，不重复接线'])
    for p,n in diff.items():
        out.writerow([p,old.get(p,'新增'),n,'' if n in ['NC','GND','+5V'] else ' '.join(k for k in nets if k!=p and nets[k]==n)])
def wi(u,idx):
    return [pins[f'U{u}-{p}'] for p in idx]
ra=[12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30,1]
do=[13,14,15,17,18,19,20,21]
di=[3,4,7,8,13,14,17,18]
qo=[2,5,6,9,12,15,16,19]
A=[f'ROM_A{i}' for i in range(8)]
D=[f'DQ{i}' for i in range(8)]
Q=wi(9,qo)
X=wi(12,qo)[:7]
H=wi(1,range(4,12))
assert Q==['STEP0','STEP1','STEP2','ADD#','CLK','WE#','OE#','A2']
assert X==['A3','A4','CY','P15','T0','T1','T2']
assert H==['3V3_A0','3V3_A1','3V3_A2','3V3_M0','3V3_M1','3V3_A3','3V3_A4','3V3_CS#']
assert wi(1,range(12,20))==D==wi(2,[11,12,13,15,16,17,18,19])==wi(6,do)==wi(3,di)
assert wi(2,[10,9,8,7,6,20,22,27])==Q[:2]+[Q[7],*X[:2],H[7],Q[6],Q[5]]
assert wi(2,[1,2,3,4,5,21,23,24,25,26])==['GND']*10
assert wi(3,qo)==A and wi(3,[11])==['CLK']
assert wi(5,di)==D[:4]+wi(4,do[:4]) and wi(5,[11])==['STEP2']
assert wi(9,di)==wi(10,do) and wi(12,di[:7])==wi(13,do[:7])
assert wi(9,[11])==wi(12,[11])==pins['X1-8'].split()
for u in [3,5,9,12]:assert wi(u,[1,10,20])==['GND','GND','+5V']
for u in [4,6,10,13]:
    assert wi(u,[22,24])==(['ADD#',H[7]] if u==6 else ['GND']*2)
    assert wi(u,[16,31,32])==['GND','+5V','+5V']
assert wi(4,ra)==A+D[4:7]+['P15']+['GND']*7
assert wi(6,ra)==A+Q[:3]+['CY']+['GND']*7
assert wi(10,ra)==Q+H[:6]+X[:2]+X[4:]
assert wi(13,ra)==A+X[2:4]+[Q[7]]+X[:2]+X[4:]+['CLK']+H[5:7]
wave,add,main,ext=[path(u).read_bytes() for u in (4,6,10,13)]
for line in (B/'ROM/SHA256SUMS.txt').read_text().splitlines():
    hashval,name=line.split()
    data=(B/'ROM'/name).read_bytes()
    assert len(data)==524288 and sha256(data).hexdigest()==hashval
source=(B.parent/'ROM-TEST/U4_7_015D.bin').read_bytes()[:256]
for a,x in enumerate(add):
    k,p=divmod(a%256,16)
    assert x==16*k+(p+k+((a>>11)&1))%16
    assert wave[a]==source[32*((a>>8)&7)+2*p+((a>>11)&1)]%16
for a,x in enumerate(ext):
    if (a>>13)&7==6:
        assert (x>>2)&1==int(((a>>10)&7)<4 and ((a&15)+(a//16%16)+(a//256%2))>15)
print('ROM hashes, additive truth table, carry and all 8 wave tables OK')

class Board:
    def __init__(self,ram=None):
        self.ram=bytearray(32) if ram is None else bytearray(ram)
        self.q,self.x,self.p,self.d,self.driver=104,0,0,128,None
        self.out=[]
        self.wr=0
        self.tick=0
    def bus(self):
        q=self.q
        a=(q&3)|((q>>5)&4)|((self.x&3)<<3)
        on=not self.d&128
        wr=on and not q&32
        rd=on and not q&64 and not wr
        alu=on and not q&8
        assert rd+alu+(self.driver is not None)<=1
        val=self.ram[a] if rd else add[self.p|((q&7)<<8)|((self.x&4)<<9)] if alu else self.driver
        if wr:
            assert val is not None
            self.ram[a]=val
        return a,val,wr
    def step(self):
        q,x,p,d=self.q,self.x,self.p,self.d
        a,val,wr=self.bus()
        n=main[q|((d&63)<<8)|((x&3)<<14)|((x&112)<<12)]
        y=ext[p|((x&12)<<6)|((q&128)<<3)|((x&3)<<11)|((x&112)<<9)|((q&16)<<12)|((d&96)<<12)]
        if not q&16 and n&16:
            assert val is not None
            self.p=val
        if not q&4 and n&4:
            assert val is not None and 20<=a<24
            w=wave[p|((val&112)<<4)|((x&8)<<8)]
            self.out.append((self.tick,a-20,w,val&15))
        self.q,self.x=n,y
        b,z,w2=self.bus()
        if wr or w2:
            assert a==b and val==z
            if wr and not w2:self.wr+=1
        self.tick+=1
    def clocks(self,m):
        for _ in range(m):self.step()
    def tx(self,b,n=0):
        it=iter(b)
        r=bytearray()
        for op in it:
            if op==128:
                self.d=next(it)
                assert next(it)==255
            elif op==130:
                v,m=next(it),next(it)
                assert m in (0,255)
                self.driver=v if m else None
            elif op==131:r.append(self.bus()[1])
            elif op==129:r.append(self.d)
            else: raise ValueError(op)
            self.bus()
            self.step()
        assert len(r)==n
        return bytes(r)

def ref(params,n):
    return [(k,(p+n*k)%h.M,w,v) for k,p,w,v in params]
def run():
    for q in range(256):
        for x in range(128):
            b=Board()
            b.q=q
            b.x=x
            # Disarmed startup can clock undefined inputs. No SRAM / ALU CE.
            for _ in range(10):
                q0,x0=b.q,b.x
                b.q=main[q0|((x0&3)<<14)|((x0&112)<<12)]
                b.x=ext[((x0&12)<<6)|((q0&128)<<3)|((x0&3)<<11)|((x0&112)<<9)|((q0&16)<<12)]
            assert (b.q,b.x)==(104,0)
    print('32768 blocked startup states converge at steady supply and stable MCLK')
    rng=random.Random(17011)
    for wb in (False,True):
        for offset in range(168):
            params=[(rng.randrange(h.M),rng.randrange(h.M),rng.randrange(8),rng.randrange(16)) for _ in range(4)]
            b=Board(h.encode(params))
            b.d=24 if wb else 28
            b.q=40
            b.clocks(2)
            assert (b.q,b.x)==(40,16)
            trace=[]
            for i in range(168):
                a,val,wr=b.bus()
                trace.append((i,b.q,b.x,a,val,wr))
                b.step()
            if wb and offset==0:
                with (B/'frame.csv').open('w',newline='') as f:
                    csv.writer(f).writerows([('tick','U9','U12','addr','data','write'),*trace])
            assert (b.q,b.x)==(40,16)
            assert b.ram==h.encode(ref(params,int(wb)))
            b.clocks(offset)
            b.d &= ~16
            b.clocks(170)
            assert (b.q,b.x)==(40 if wb else 168,0),(offset,b.q,b.x)
            frames=len(b.out)//4
            assert frames in (2,3) and b.wr==20*frames*wb
            assert b.ram==h.encode(ref(params,frames*wb)),offset
            assert len(b.out)==frames*4
            for i,(clock,c,w,v) in enumerate(b.out):
                k0,p0,w0,v0=ref(params,i//4*wb)[i%4]
                assert clock==b.out[0][0]+42*i and c==i%4
                assert (w,v)==(source[w0*32+(p0>>15)]&15,v0),(i,c,w,v,p0,w0)
    print('336 run/stop offsets, independent 20-bit phase+step, exact TDM spacing and RAM match')
    b=Board()
    h.sleep=lambda t:b.clocks(round(t*4e6))
    h.bench(b.tx,15,.1)
    assert b.driver is None and b.d==128 and all(x[3]==0 for x in b.out[-4:])
    print('offline MPSSE playback and mute OK. No hardware, delay or analog qualification.')
if __name__=='__main__':run()

def failures():
    for stuck in [0,1]:
        b=Board(h.encode([(1,15,0,0)]*4))
        b.d=24
        b.q=40
        b.clocks(2)
        for _ in range(168):
            b.x=b.x&~4|stuck*4
            b.step()
        assert b.ram!=h.encode([(1,16,0,0)]*4)
    print('CY stuck low/high each rejected by directed carry case')
    for a in range(32):
        b=Board(bytes(range(32)))
        b.tx(h.put(a,255))
        assert b.tx(h.get(a),1)==bytes([255])
        assert all(val==(255 if j==a else j) for j,val in enumerate(b.ram))
    print('32 independent host address tests pass')
if __name__=='__main__':failures()

