"""015D only. Build the 4-bit SST39SF040 image without opening USB."""
import csv, hashlib, math
from pathlib import Path
root=Path(__file__).resolve().parent
# Mirror pairs total 15, preserving the 7.5-code centre of symmetric waves.
s=[round(7.5+7.5*math.sin(math.pi*i/16)) for i in range(16)]
t=[round(15*i/16) for i in range(16)]
up=[i//2 for i in range(32)]
waves={'sine':s+[15-x for x in s], 'triangle':t+[15-x for x in t],
       'saw_up':up,'saw_down':up[::-1]}
for name,width in [('square_50',16),('pulse_25',8),('pulse_12.5',4),('pulse_37.5',12)]:
    waves[name]=[15]*width+[0]*(32-width)
assert len(waves)==8
data=bytearray()
with (root/'waves.csv').open('w',newline='',encoding='utf-8-sig') as f:
    out=csv.writer(f)
    out.writerow(['wave','hex address','code','Q7','Q6','Q5','Q4'])
    for name,w in waves.items():
        assert len(w)==32 and min(w)==0 and max(w)==15
        for x in w:
            out.writerow([name,format(len(data),'02X'),x,*format(x,'04b')])
            data.append(x)
assert len(data)==256 and data[0x50]==8
p=root/'U4_SST39SF040_015D_R2R_4bit.bin'
p.write_bytes(data+b'\xff'*(524288-len(data)))
raw=p.read_bytes()
assert len(raw)==524288 and raw[:256]==data and all(x==255 for x in raw[256:])
digest=hashlib.sha256(raw).hexdigest()
(root/'SHA256SUMS.txt').write_text(digest+'  '+p.name+'\n',encoding='ascii')
print(p,digest)
