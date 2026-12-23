"""Offline only. No import of USB drivers or hardware programs."""
from pathlib import Path
from hashlib import sha256
import csv
import json
import re

if not __debug__:
    raise SystemExit("Assertions required. Run python -I check.py")
root = Path(__file__).resolve().parent
raw = root/'04-原始数据'
sch = root/'01-原理图'
net = root/'02-网表'
items = (root/'SHA256SUMS.txt').read_text('utf8').splitlines()
for row in items:
    h, name = row.split('  ', 1)
    path = (root/name).resolve()
    assert root in path.parents and sha256(path.read_bytes()).hexdigest()==h, name
print(len(items),'file hashes checked')
for doc in root.rglob('*.md'):
    for link in re.findall(r'\]\(([^)]+)\)',doc.read_text('utf8')):
        assert (doc.parent/link).is_file(), link

# Decode the original net ports and NC marks by their pin coordinates.
shapes=json.loads((sch/'sheet.json').read_bytes())['shape']
flags={}
ports={}
for obj in shapes:
    a=obj.split('~')
    if a[0] in ('O','F'):
        pos=tuple(a[1:3] if a[0]=='O' else a[2:4])
        assert pos not in flags
        flags[pos]='NC' if a[0]=='O' else obj.split('^^')[2].split('~')[0]
    if a[0]=='LIB':
        pieces=obj.split('#@$')
        pins=[p for p in pieces if p.startswith('P~')]
        if not pins:
            continue
        ref=next(p.split('~')[12] for p in pieces if p.startswith('T~P~'))
        for pin in pins:
            prefix=pin.split('^^')[0].split('~')
            xy=tuple(prefix[4:6])
            assert xy not in ports
            ports[xy]=(ref+'-'+prefix[3],pin.split('^^')[3].split('~')[4])
assert set(ports)==set(flags) and len(flags)==50
pinlist={key:(name,flags[xy]) for xy,(key,name) in ports.items()}
assert len(pinlist)==50 and list(flags.values()).count('NC')==7
with (net/'pins.csv').open(encoding='utf-8-sig',newline='') as f:
    rows=list(csv.reader(f))[1:]
assert len(rows)==50 and {u+'-'+p:(name,n) for u,p,name,n,_ in rows}==pinlist
js={}
for entry in json.loads((net/'nets.json').read_bytes())['nets']:
    for pp in entry['pins']:
        k=pp['designator']+'-'+str(pp['pinNumber'])
        assert k not in js
        js[k]=(pp['pinName'],entry.get('name','NC'))
assert js==pinlist
protel=(net/'SRAM.net').read_text('utf8')
assert set(re.findall(r'^\[\n([^\n]+)',protel,re.M))=={'J4','U6'}
blocks=re.findall(r'^\(\n(.*?)^\)',protel,re.S|re.M)
assert len(blocks)==14
endpoints={}
for block in blocks:
    name,*refs=block.split()
    assert len(refs)>=2
    for pp in refs:
        assert pp not in endpoints
        endpoints[pp]=name
assert len(endpoints)==43 and endpoints=={k:n for k,(_,n) in pinlist.items() if n!='NC'}
for i,ram_pin in enumerate((11,12,13,15,16,17,18,19)):
    assert endpoints[f'J4-{12+i}']==endpoints[f'U6-{ram_pin}']==f'T_DQ{i}'
for j,(ram_pin,signal) in enumerate(((21,'A0'),(27,'WE#'),(22,'OE#'),(20,'CE#')),8):
    assert endpoints[f'J4-{j}']==endpoints[f'U6-{ram_pin}']=='3V3_T_'+signal
print('Native sheet / Protel / JSON / CSV: J4 U6, 50 pins, 14 nets, 43 endpoints, 7 NC')

def log(name):
    return (raw/name).read_text('utf-16').splitlines()

idle=log('idle.log')
assert len(idle)==4 and "'location': 26" in idle[0]
for row,expected in zip(idle[1:],(0xe0,0xf0,0xe0)):
    tag,level,samples=row.split()
    assert tag=='idle' and int(level,16)==expected and len(samples)==32
    assert all(v&0xf0==expected for v in bytes.fromhex(samples))
print('48 control reads checked')
for n in (256,4096):
    meta=(raw/f'ram-{n}.time').read_text().splitlines()
    assert meta[2]=='0'
    console=log(f'ram-{n}.log')
    assert console[0].endswith(meta[3]) and console[-1]==f'Verified PC increments: {n}'
    assert console[1:-1]==['RAM[0] read back '+s for s in ('FF','00','01','02')]
    with (raw/meta[3]).open(newline='') as f:
        r=list(csv.reader(f))[1:]
    assert len(r)==40+3*n
    patterns=[0,255,85,170]+[1<<j for j in range(8)]+[255-(1<<j) for j in range(8)]
    def verify(row,tag,i,addr,v):
        assert row==[tag,str(i),str(addr),f'{v:02X}',f'{v:02X}'],row
    for j,v in enumerate(patterns):
        verify(r[2*j],'pattern',j,0,v)
        verify(r[2*j+1],'pattern',j,1,255-v)
    for j in range(n):
        k=40+3*j
        verify(r[k],'before',j,0,(254+j)%256)
        verify(r[k+1],'after',j,0,(255+j)%256)
        verify(r[k+2],'guard',j,1,165)
    print(meta[3],len(r),'rows checked,',n,'increments passed')
with (raw/'reverse.csv').open(newline='') as f:
    r=list(csv.reader(f))[1:]
assert len(r)==1280
for j,row in enumerate(r):
    step=(1,3,17,127,255)[j//256]
    k=j%256
    after=(254+(k+1)*step)%256
    assert list(map(int,row))==[step,k,90,(254+k*step)%256,after,after,90]
for i in range(5):
    assert len({row[5] for row in r[256*i:256*(i+1)]})==256
print('reverse.csv 1280 updates with before/after guard passed')
reverse=log('reverse.log')
assert reverse[1:-1]==[f'RAM[1] step {s} 256 verified, guard RAM[0] 5A' for s in (1,3,17,127,255)]
assert reverse[-1]=='1 second selected-off retention read 5A FE'
print('PASS: 5632 read-modify-write operations, 40 pattern pairs, final 5A FE')
