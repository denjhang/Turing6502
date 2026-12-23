from pathlib import Path
import csv
from hashlib import sha256
root=Path(__file__).resolve().parent
if not __debug__:raise SystemExit('run with assertions')
for line in (root/'SHA256SUMS.txt').read_text('ascii').splitlines():
    expected,name=line.split('  ',1)
    assert Path(name).name==name and sha256((root/name).read_bytes()).hexdigest()==expected,name
def log(name):
    return (root/name).read_text('utf-16').splitlines()

idle=log('idle.log')
assert len(idle)==4 and "'location': 26" in idle[0]
for row,expected in zip(idle[1:],(0xe0,0xf0,0xe0)):
    tag,level,samples=row.split()
    assert tag=='idle' and int(level,16)==expected and len(samples)==32
    assert all(v&0xf0==expected for v in bytes.fromhex(samples))
print('48 control reads checked')
for n in (256,4096):
    meta=(root/f'ram-{n}.time').read_text().splitlines()
    assert meta[2]=='0'
    console=log(f'ram-{n}.log')
    assert console[0].endswith(meta[3]) and console[-1]==f'Verified PC increments: {n}'
    assert console[1:-1]==['RAM[0] read back '+s for s in ('FF','00','01','02')]
    with (root/meta[3]).open(newline='') as f:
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
with (root/'reverse.csv').open(newline='') as f:
    r=list(csv.reader(f))[1:]
assert len(r)==1280
for j,row in enumerate(r):
    step=(1,3,17,127,255)[j//256]
    k=j%256
    after=(254+(k+1)*step)%256
    assert list(map(int,row))==[step,k,90,(254+k*step)%256,after,after,90]
print('reverse.csv 1280 updates with before/after guard passed')
reverse=log('reverse.log')
assert reverse[1:-1]==[f'RAM[1] step {s} 256 verified, guard RAM[0] 5A' for s in (1,3,17,127,255)]
assert reverse[-1]=='1 second selected-off retention read 5A FE'
print('PASS: 5632 read-modify-write operations, 40 pattern pairs, final 5A FE')

