"""WSG10 MB-102. Physical pins -> occupied holes -> jumpers -> extracted net check."""
import csv, json, math, os, hashlib
from pathlib import Path
from collections import defaultdict,Counter
os.chdir(Path(__file__).resolve().parent)
grid=json.loads(Path('mb102.json').read_text())
boards='DCBA'  # Viewed clockwise, col 1 at the top, A on the left
holes={};group=defaultdict(list);used={};claimed={};parts=[];pins=[];wires=[]
design={(u,p):n for u,p,n,_ in list(csv.reader(open('../flash/nets.csv',encoding='utf-8-sig')))[1:]}
logical=set()
for b in boards:
    for h,(x,y,node) in grid.items():
        if '+' in node or '-' in node:
            node+='L' if int(h[2:])<=25 else 'R'
        name=b+'.'+h
        holes[name]=(x,round(y+boards.index(b)*22.4,2),b+node)
        group[b+node].append(name)
def key(h):return holes[h][2]
def xy(h):return holes[h][:2]
def dist(a,b):return math.dist(xy(a),xy(b))
def take(h,name,n):
    assert h in holes and h not in used,(h,name,used.get(h))
    net=n if n!='NC' else 'NC.'+name
    assert claimed.setdefault(key(h),net)==net,(h,net,claimed[key(h)])
    used[h]=name
def part(u,kind,model,terminals):
    p=dict(id=u,type=kind,model=model,pins=[])
    for i,s,n,h in terminals:
        take(h,f'{u}.{i}',n)
        p['pins'].append([i,s,n,h])
        pins.append([u,model,i,s,n,h])
    parts.append(p)
def passive(u,k,v,a,b,n,m):
    part(u,k,v,[(1,'1',n,a),(2,'2',m,b)])
def wire(a,b,n):
    id='W%03d'%(len(wires)+1)
    take(a,id,n);take(b,id,n)
    wires.append(dict(id=id,a=a,b=b,net=n))
def free(node):
    return [h for h in group[node] if h not in used]
def rail(b,y,net,x,side=None):
    k=b+y+('+' if net=='+5V' else '-')
    return min((h for q in (side or 'LR') for h in free(k+q)),key=lambda h:abs(xy(h)[0]-x))
def dip(u,model,b,col,pinmap,wide=False,osc=False):
    # Notch to left. Physical pin 1 lower left.
    pinmap=pinmap.split(); half=len(pinmap)//2
    t=[]
    for i,s in enumerate(pinmap,1):
        row=('dh' if wide else 'ef')[i>half]
        h=f'{b}.{row}{col+(i-1 if i<=half else 2*half-i)}'
        if s=='-':
            for r in ('de' if i<=half else 'fgh'):
                reserved=h.replace('.'+row,'.'+r)
                if reserved in used:raise ValueError(reserved)
                used[reserved]='body:'+u
            continue
        if s in ['GND','+5V','NC','CLK','3V3']:n=s
        else:
            n=design[u,s]; logical.add((u,s))
        t.append((i,s,n,h))
        # Plastic covers unused contacts between DIP leads and centre slot.
        if wide:
            for r in ('e' if i<=half else 'fg'):
                blocked=h.replace('.'+row,'.'+r)
                assert blocked not in used
                used[blocked]='body:'+u
    part(u,'osc' if osc else 'dip',model,t)
    power=next(h for _,_,n,h in t[::-1] if n in ('+5V','3V3'))
    node=key(power)
    x=xy(power)[0]
    # The cap must not bridge above a jumper head in the same five-hole strip.
    pos=min(free(node),key=lambda h:xy(h)[1])
    passive('C'+u,'cap','100n',pos,rail(b,'T','GND',x),claimed[node],'GND')
reg='OE# Q0 D0 D1 Q1 Q2 D2 D3 Q3 GND CP Q4 D4 D5 Q5 Q6 D6 D7 Q7 +5V'
flash='A18 A16 A15 A12 A7 A6 A5 A4 A3 A2 A1 A0 DQ0 DQ1 DQ2 GND DQ3 DQ4 DQ5 DQ6 DQ7 CE# A10 OE# A11 A9 A8 A13 A14 A17 WE# +5V'
ram='A5 A6 A7 A8 A9 A10 A11 A12 A13 A14 IO0 IO1 IO2 GND IO3 IO4 IO5 IO6 IO7 CE# A0 OE# A1 A2 A3 A4 WE# +5V'
for u,x in [('U0a',20),('U0b',31)]:
    dip(u,'74LS373','A',x,reg.replace('CP','LE'))
for u,b,x in [('U1A','A',42),('U1B','A',53),('U4A','B',18),('U4B','B',46),('U8A','C',38),('U8B','D',2)]:
    dip(u,'74HCT374',b,x,reg)
for u,b,x in [('U2','B',1),('U3','B',29),('U6','C',48),('U7','D',14)]:
    dip(u,'SST39SF040',b,x,flash,True)
dip('U5','CY62256N','C',23,ram,True)
dip('U12','74LVC245','C',1,'DIR A0 A1 A2 A3 A4 A5 A6 A7 GND B7 B6 B5 B4 B3 B2 B1 B0 OE# 3V3',True)
dip('U11','74HCT574','C',12,'OE# D0 D1 D2 D3 D4 D5 D6 D7 GND CP Q7 Q6 Q5 Q4 Q3 Q2 Q1 Q0 +5V')
dip('U9','74HCT377','D',32,reg.replace('OE#','E#'))
for u,x in [('W9',44),('W10',54)]:
    dip(u,'TLC7524','D',x,'OUT1 OUT2 GND DB7 DB6 DB5 DB4 DB3 DB2 DB1 DB0 CS# WR# +5V REF RFB')
dip('X1','4 MHz','B',57,'NC - - - - - GND CLK - - - - - +5V',True,True)
assert logical==set(design),set(design)-logical
# User's USB-C module rotated so the USB jack faces row 1.
ft=['C'+str(j) for j in range(8)]+['D3','D4','D5','D6','D7','3V3']
ftpoints=[]
for row,labels in [('b','3V 5V GND D0 D1 D2 D3 D4 D5 D6 D7'),('h','GND C9 C8 C7 C6 C5 C4 C3 C2 C1 C0')]:
    for i,s in enumerate(labels.split()):
        n='3V3' if s=='3V' else s if s in ft or s=='GND' else 'NC'
        ftpoints.append((('L' if row=='b' else 'R')+str(i+1),s,n,f'A.{row}{i+3}'))
part('FT','module','CJMCU FT232H USB-C',ftpoints)
for x in range(1,16):
    for r in 'bcdefgh':
        used.setdefault(f'A.{r}{x}','reserved:CJMCU')
land={}
for i,n in enumerate(ft):
    h=next(h for _,_,v,h in ftpoints if v==n)
    target='U0a' if n.startswith('C') else 'U12' if n in ('D3','3V3') else 'U0b'
    dest=next(p[-1] for p in pins if p[0]==target and p[4]==n)
    land[n]=min(free(key(dest)),key=lambda q:dist(h,q))
    wire(f'A.{"j" if h[2]=="h" else "a"}{h[3:]}',land[n],n)
for port,n,h in [('J5V','+5V','B.T+2'),('JGND','GND','B.T-2'),('JOUT','IOUT','D.a54'),('JFB','RFB','D.j54')]:
    part(port,'port',n,[(1,n,n,h)])
assert all(p['type'] in ('module','dip','osc','cap','port') for p in parts)
assert Counter(p['model'] for p in parts if p['type']=='dip')==Counter({
    '74LS373':2,'74HCT374':6,'74HCT377':1,'74HCT574':1,'74LVC245':1,
    'CY62256N':1,'SST39SF040':4,'TLC7524':2})
assert all(p['model']=='100n' for p in parts if p['type']=='cap')
# Every rail has a centre bridge. Also connect top to bottom and board to board.
for b in 'ABCD':
    for n,s in [('+5V','+'),('GND','-')]:
        for y in 'TB':
            wire(rail(b,y,n,32,'L'),rail(b,y,n,32,'R'),n)
        wire(rail(b,'T',n,62),rail(b,'B',n,62),n)
        if b!='A':
            wire(rail(chr(ord(b)-1),'T',n,6),rail(b,'B',n,6),n)
# Attach each supply column to the nearest rail.
for node,n in list(claimed.items()):
    if n not in ['+5V','GND'] or node[1]!='c':continue
    a=free(node)
    assert a,node
    is_top=node.endswith('U')
    h=min(a,key=lambda h:xy(h)[1]*(1 if is_top else -1))
    wire(h,rail(node[0],'T' if is_top else 'B',n,xy(h)[0]),n)
# Minimum-distance spanning tree with per-column contact limits.
nets=defaultdict(set)
for p in pins:
    u,_,_,_,n,h=p
    if n not in ['+5V','GND','NC']:nets[n].add(key(land[n]) if u=='FT' else key(h))
for n,ns in sorted(nets.items()):
    if len(ns)<2:continue
    connected={min(ns)}
    while ns-connected:
        candidates=[(dist(a,b),a,b) for u in sorted(connected) for v in sorted(ns-connected)
                    for a in free(u) for b in free(v)]
        assert candidates,(n,ns,connected)
        _,a,b=min(candidates)
        wire(a,b,n); connected.add(key(b))
# Check by reconstructing every electrical node from actual wire endpoints.
parent={k:k for k in group}
def root(x):
    while parent[x]!=x:x=parent[x]
    return x
for w in wires:parent[root(key(w['a']))]=root(key(w['b']))
actual=defaultdict(set);expected=defaultdict(set)
for u,_,i,_,n,h in pins:
    k=root(key(h));net=n if n!='NC' else f'{u}.{i}.NC'
    actual[k].add(net);expected[net].add(k)
assert all(len(s)==1 for s in actual.values()),'short'
assert all(len(s)==1 for s in expected.values()),'open'
def family(n):
    if n.startswith(('WAVE','VOL','WREF','IOUT','RFB')):return 'AUDIO'
    if n in ('GND','+5V','3V3'):return n
    if n.startswith(('DQ','WB','RB','RES')):return 'DATA'
    if n.startswith(('CLK','WE#','OE#','DRIVE#','MARK','NEXT','SYNC')):return 'TIMING'
    if n[0] in 'CD' or n.startswith(('BUS','WR#','RUN','A0','S1_','S2_','HOST')):return 'HOST'
    return 'STATE'
for w in wires:
    w['kind']=family(w['net'])
    span=dist(w['a'],w['b'])*2.54
    w['span']=round(span,1)
    w['length']=next(x for x in (30,40,50,65,75,100,120,150,200,250,300,400) if x>=span+24)
    w['cross']=w['a'][0]!='F' and w['a'][0]!=w['b'][0]
    w['from']=','.join(p[0]+'.'+str(p[2]) for p in pins if key(p[-1])==key(w['a']))
    w['to']=','.join(p[0]+'.'+str(p[2]) for p in pins if key(p[-1])==key(w['b']))
contacts=[h for *_,h in pins]+[w[e] for w in wires for e in ('a','b')]
assert len(set(contacts))==len(contacts)==len(set(map(xy,contacts))), 'overlapping physical contacts'
assert len(set(map(xy,holes)))==len(holes)
def table(file,rows):
    with open(file,'w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rows)
table('pins.csv',[['part','model','pin','function','net','hole']]+pins)
table('jumpers.csv',[list(wires[0])]+[list(w.values()) for w in wires])
table('bom.csv',[['model','qty','part']]+[[m,sum(p['model']==m for p in parts),','.join(p['id'] for p in parts if p['model']==m)] for m in sorted({p['model'] for p in parts if p['type']!='port'})])
stats=dict(holes=len(holes),leads=len(pins),jumpers=len(wires),cross=sum(w['cross'] for w in wires),ic=sum(p['type']=='dip' for p in parts),nets=len(expected),lengths=Counter(w['length'] for w in wires))
stats.update(contacts=len(contacts))
Path('layout.json').write_text(json.dumps(dict(holes=holes,parts=parts,wires=wires,stats=stats),separators=(',',':')),'utf8')
print(stats)
