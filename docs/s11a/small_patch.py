"""S11A R2 small patch, in-memory ROM and wiring study only. No device I/O."""
from pathlib import Path
import json
import csv
from collections import defaultdict
from hashlib import sha256

A = Path(__file__).resolve().parents[2]/'WSG-57910/11A'
old = json.loads((A/'pins.json').read_text(encoding='utf-8-sig'))
pins = old.copy()
ra = [12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30,1]
di = [3,4,7,8,13,14,17,18]
qo = [2,5,6,9,12,15,16,19]
do = [13,14,15,17,18,19,20,21]
base = (A/'ROM/U4_S11A_SST39SF040.bin').read_bytes()
assert sha256(base).hexdigest()=='ba0487e245a6332331b33c1df3cf3e51bd63e1e3cb1e18256579c3d57bc65237'


def wire(u,pp,ns):
    for i,net in zip(pp,ns,strict=True):
        k=f'U{u}-{i}'
        assert k in pins
        pins[k]=net


def nets(u,pp):
    return [pins[f'U{u}-{i}'] for i in pp]


host=['3V3_D'+str(i) for i in range(7)]
wire(1,range(12,20),host[:6]+['ACK','RDATA'])
wire(1,[7,8,9,10],['3V3_A3','3V3_A4',host[6],'3V3_REQ'])
wire(10,[25,4,28],['3V3_A3','3V3_A4',host[6]])
wire(6,ra[8:10],['OP0','OP1'])
wire(6,ra[12:],host)
wire(4,ra[12:15],host[:3])
wire(4,[18],['RBIT'])
wire(12,[13],['WE#'])
wire(13,[18,21,30,1],['OP0','OP1','RBIT','3V3_REQ'])
for k,n in pins.items():
    if n in ('T0','T1','T2'):
        pins[k]={'T0':'END#','T1':'ACK','T2':'RDATA'}[n]

FS=4e6/168
# Codes 0..15 are full words near major carries. Codes 120..127 bypass K.
K=[0x0ffff]+[i<<16 for i in range(1,16)]+[
    round(440*2**((i-69)/12)*2**20/FS) for i in range(16,120)]
# A digit operation only uses one nibble of its codebook entry. The MIDI
# words already contain every possible value for each of the lower digits.
DIGIT_CODES=tuple(tuple(next(i for i,k in enumerate(K) if k>>(4*j)&15==v)
                        for v in range(16)) for j in range(5))


def wave(a):
    return (base[a&4095]&15)|(((a>>((a>>12)&7))&1)<<4)


def alu(a):
    p,op,cy,v=a&255,(a>>8)&7,(a>>11)&1,a>>12
    if op==7:
        return p if cy else v
    k=p>>4
    if op&3 and v<120:
        j=(op&3)-1+(0 if op&4 else 2)
        k=(K[v]>>(4*j))&15
    return (k<<4)|((p+(p>>4)+cy)&15)


I,R,V,W,L,S=104,40,96,64,16,4


def main(a):
    q=a&255
    ch=q&3
    idx=((a>>13)&6)|(q>>7)
    target=(a>>8)&3
    cmd=(a>>10)&7
    hit=bool(a&131072) and target==ch
    if idx>5:
        return I
    if not a&65536:
        return I|(S if idx in (5,0) else 0)|(((ch+1)&3) if idx==5 else ch)|((1-(idx&1))<<7)
    s=q&124
    # STEP2 stays high through the next two digits. Only the rising edge
    # clocks U5. Its level doubles as a bank select on the old U6-23 wire.
    first=S if idx<2 else 0
    tag=S if idx==5 else first
    if s==I|first:
        n=R|first
    elif s==R|first:
        n=R|L|tag
    elif s==R|L|tag:
        n=I|tag|(0 if idx==5 and hit and cmd==5 else L)
    elif s in (I|L|tag,I|S):
        update=hit and (cmd==idx or idx<5 and cmd==6)
        n=V|tag|(0 if update else L)
    elif s in (V|tag,V|tag|L):
        n=s&~32
    elif s in (W|tag,W|tag|L):
        n=(V|tag|(L if ch==target else 0)) if idx==5 else s|32
    else:
        n=I|first
    return n|ch|(q&128)


def ext(a):
    idx=(a>>10)&7
    cy,aux=(a>>8)&1,(a>>9)&1
    end=not a&8192
    ack,bit,clk,mux,req=[(a>>i)&1 for i in range(14,19)]
    op=3 if idx==5 else ((1+idx if idx<2 else idx-1) if idx<5 and not clk else 0)
    if idx>5:
        idx=cy=aux=ack=bit=op=0
    elif end:
        if idx==5:
            # Only the addressed voice marks its last tick. A held REQ is
            # executed on the NEXT visit, including all five pitch digits.
            if clk:
                if not ack and req:
                    bit=mux
                ack=req
            cy=aux=0
        else:
            if ack and not clk:
                bit=mux
            cy=int(idx<4 and (a&15)+((a>>4)&15)+cy>=16)
            if idx==3:
                aux=(a>>3)&1
        idx=(idx+1)%6
    elif idx==5:
        cy=clk
    return (idx>>1)|(cy<<2)|(aux<<3)|((op&1)<<4)|(ack<<5)|(bit<<6)|((op>>1)<<7)


def check_wires():
    # Reconstruct documented later branches. The remaining original wires
    # are assumptions, with one star and one daisy chain for comparison.
    def group(d,k):
        return d[k] if d[k]!='NC' else '!'+k
    pairs={(group(old,k),group(pins,k)) for k in old}
    print('ideal splits, joins',len(pairs)-len({s for s,t in pairs}),len(pairs)-len({t for s,t in pairs}))
    for chain in [False,True]:
        parent={k:k for k in old}
        def root(k):
            while parent[k]!=k:
                k=parent[k]
            return k
        edges=[]
        def add(k,l):
            assert old[k]==old[l]
            if root(k)!=root(l):
                parent[root(k)]=root(l)
                edges.append((k,l))
        with (A/'wires.csv').open(encoding='utf-8-sig') as f:
            for _,n,k,l in list(csv.reader(f))[1:]:
                if k!='电源轨':
                    add(k,l)
        for j,k in enumerate(qo):
            add(f'U9-{k}',f'U10-{12-j}')
        g=defaultdict(list)
        for k,n in old.items():
            if n!='NC':
                g[n].append(k)
        order=['U2','U6','U3','U5','U1','U9','U10','U4','U12','U13']
        for n,pp in g.items():
            rail=n in ('+5V','GND')
            def rank(k):
                u=k.split('-')[0]
                return old[k]!=pins[k] if rail else (order.index(u) if u in order else 99)
            pp.sort(key=rank)
            for j,k in enumerate(pp[1:]):
                add(pp[j if chain and not rail else 0],k)
        changed=[(k,l) for k,l in edges if group(pins,k)!=group(pins,l)]
        # Preserve every old edge that still has a common name in the new
        # netlist. Count how many additional joins are needed for continuity.
        parent={k:k for k in old}
        for k,l in edges:
            if (k,l) not in changed:
                parent[root(k)]=root(l)
        new_nets=defaultdict(set)
        for k,n in pins.items():
            if n!='NC':
                new_nets[n].add(root(k))
        need={n:len(parts)-1 for n,parts in new_nets.items() if len(parts)>1}
        print('chain' if chain else 'star',len(changed),'old wires to move or remove',
              sum(need.values()),'connections to rebuild',need)


if __name__=='__main__':
    check_wires()
