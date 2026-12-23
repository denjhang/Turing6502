"""017 S11B. Offline candidate only. No USB or programming access."""
import csv,json,hashlib
from pathlib import Path
B=Path(__file__).resolve().parent
A=B.parent/'11A'
ROM=B/'ROM'
ra=[12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30,1]
old=json.loads((A/'pins.json').read_text(encoding='utf-8-sig'))
pins=old.copy()
def setpins(p,n):
    for k in p.split():
        assert k in old
        pins[k]=n
# D0,1,2,5,6 retain their physical functions. D3=REQ D4=RD D7=ACK.
setpins('U1-7 U12-17','3V3_REQ')
setpins('U1-8 U6-23','3V3_RD')
setpins('U10-25','3V3_A4')
setpins('U2-20 U6-24 U10-4','GND')
setpins('U6-27','CLK')
setpins('U6-26','STEP2')
for i in range(7):
    setpins(f'U1-{12+i} U6-{ra[12+i]}'+(f' U4-{ra[12+i]}' if i<3 else ''),f'3V3_D{i}')
setpins('U4-18 U13-30','RBIT')
setpins('U12-13','WE#')
setpins('U13-18 U13-20','NC')
setpins('U12-12 U10-2 U13-28','END#')
setpins('U12-15 U10-30 U13-29 U1-11','ACK')
setpins('U12-16 U10-1 U13-3','REQ')
setpins('U12-18 U13-21','NX7')
setpins('U12-19 U13-1 U1-19','RDATA')
base=(A/'ROM/U4_S11A_SST39SF040.bin').read_bytes()
assert hashlib.sha256(base).hexdigest()=='ba0487e245a6332331b33c1df3cf3e51bd63e1e3cb1e18256579c3d57bc65237'

def wave(a):
    return (base[a&4095]&15)|(((a>>((a>>12)&7))&1)<<4)

def alu(a):
    p=a&255
    service=not (a&256 or a&1024)
    data=(a>>12)&127
    if a&512:
        return data if service else p
    low=(p+(p>>4)+((a>>11)&1))&15
    if service:
        return ((data&15)<<4)|(0 if data&16 else low)
    return (p&240)|low

def main(a):
    q=a&255
    ch=q&3
    idx=((a>>13)&6)|(q>>7)
    target=((a>>8)&7)|((a>>10)&8)|((a>>7)&16)
    hit=(a>>17)==2 and target==idx*4+ch
    if idx>5:
        return 0x68
    if not a&65536: # T6, WE# low sampled one tick ago
        return 0x68|(((ch+1)&3) if idx==5 else ch)|((1-(idx&1))<<7)
    w=4 if idx==5 else 0
    s=q&124
    if s==0x68: n=0x28
    elif s==0x28: n=0x2c if w else 0x38
    elif s==0x2c and w: n=0x3c
    elif s==(0x38|w): n=0x78|w
    elif s==(0x78|w): n=(0x60 if hit else 0x70)|w
    elif s in (0x60|w,0x70|w): n=s&~32
    elif s in (0x40|w,0x50|w): n=s|32
    else: n=0x68
    return n|ch|(q&128)

def ext(a):
    idx=(a>>10)&7
    x=(a>>6)&12
    ack=(a>>14)&1
    req=(a>>15)&1
    bit=(a>>18)&1
    if idx>5:
        idx=x=ack=0
    elif not a&8192:
        if not a&65536 and req and not ack:
            ack=1
            bit=(a>>17)&1
        cy=int(idx<4 and (a&15)+((a>>4)&15)+((x>>2)&1)>=16)
        x=(cy<<2)|((a if idx==3 else x)&8)
        idx=(idx+1)%6
        if not idx: x=0
    return (idx>>1)|x|((ack&req)<<5)|(bit<<7)

def path(u):
    return ROM/f'U{u}_S11B_SST39SF040.bin'
def build():
    ROM.mkdir(exist_ok=True)
    lines=[]
    for u,fn in [(4,wave),(6,alu),(10,main),(13,ext)]:
        data=bytes(map(fn,range(524288)))
        path(u).write_bytes(data)
        lines.append(hashlib.sha256(data).hexdigest()+'  '+path(u).name)
    (ROM/'SHA256SUMS.txt').write_text('\n'.join(lines)+'\n',encoding='ascii')
    (B/'pins.json').write_text(json.dumps(pins,indent=2),encoding='utf8')
    with (B/'changes.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['端点','S11A','S11B','目标同网端点'])
        for pin,n in pins.items():
            if old[pin]!=n:
                w.writerow([pin,old[pin],n,' '.join(k for k,v in pins.items() if v==n and k!=pin) if n not in ('NC','GND') else ''])
    print(*lines,sep='\n')
if __name__=='__main__':build()
