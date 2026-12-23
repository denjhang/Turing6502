"""WSG S family. Offline ROM compiler, never opens any USB device."""
from pathlib import Path
import json,struct,hashlib
root=Path(__file__).resolve().parent
old=root.parent/'WSG-Phase-Weighted/registers'
auto=root.parent/'WSG-Auto-Loop-017/registers'
waves=(root.parent/'WSG-Phase-R2R-015D/ROM/U4_SST39SF040_015D_R2R_4bit.bin').read_bytes()[:256]
MASK=(1<<20)-1
T=(0,4,5,7,6,2,3,1)
# Four seed notes at 4 MHz, 256 clocks/frame.
SEED=[round(x*2**20*256/4e6) for x in (261.625565,329.627557,391.995436,523.251131)]
DIP=[12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30,1]
DQ=[13,14,15,17,18,19,20,21]
IN=[3,4,7,8,13,14,17,18]
Q=[2,5,6,9,12,15,16,19]
EA=[*range(21,30),31,32,33,34,35,36,37]
ED=[*range(19,11,-1),*range(10,2,-1)]
def bits(s,n):return [s+str(k) for k in range(n)]
def pins(n):
    src=json.loads((auto/'candidate.json').read_text())
    e={}
    def copy(u,d=None,base=src):
        for k,v in base.items():
            if k.split('-')[0]==u:e[(d or u)+'-'+k.split('-')[1]]=v
    def setp(i,pins,nets):
        assert len(pins)==len(nets)
        for p,v in zip(pins,nets):
            k=f'U{i}-{p}'
            assert k in e
            e[k]=v
    a=bits('SL',3)+bits('CH',2)
    dq=bits('DQ',8)
    pair=bits('P',8)
    aux=bits('AUX',4)
    addr=bits('3V3_A',5)
    dat=bits('3V3_D',4)
    if n==7:
        import csv
        # Use the playing board as the authority for all digital pins.
        prev=root.parent/'WSG-Phase-R2R-015D'
        with (prev/'pins.csv').open(encoding='utf-8-sig') as f:
            rows=csv.reader(f);next(rows)
            e={ref+'-'+pin:label for ref,pin,_,label,_ in rows}
        for k in list(e):
            if k.startswith('R') and int(k.split('-')[0][1:])>=7:del e[k]
        for i in range(7,12):copy('R'+str(i))
        # Keep 015D3 signal names. D7 now selects A2, not the SRAM CE pin.
        setp(2,[8,9,10,20],[e['U1-11'],e['U1-5'],e['U1-4'],'GND'])
        return e
    if n not in (9,10):raise ValueError(n)
    for u in 'U1 U2 U3 U5 U6 U7 U8 U9 X1 C1 C2 C3 C4 C5 C6 C7 C8'.split():copy(u)
    for i in range(1,12):copy('R'+str(i))
    copy('U10','U4')
    copy('U11','U10')
    # Current state, registered strobes and state feedback.
    t=['T0','T1','LOAD']
    setp(3,Q,pair)
    setp(3,[18],['P3'])
    setp(4,Q,['RAM_OE#','WE#','ADD#','OUT']+aux)
    setp(5,IN,dq)
    setp(10,EA,t+a+aux+pair[3:6]+['DQ7'])
    if n==9:
        setp(1,range(4,20),['3V3_SEED']+['NC']*6+['3V3_RST']+dq)
        mode=a+['OUT','3V3_SEED']
    else:
        copy('U4','U11')
        mode=bits('CMD',7)
        setp(1,range(4,20),addr+['3V3_WR',dat[3],'3V3_RST']+dq[:4]+['VALID']+dat[:3])
        setp(11,DIP,a+addr+dat+['3V3_WR','OUT','RAM_OE#','ADD#','GND'])
        setp(11,DQ,mode+['VALID'])
        setp(11,[22,24],['GND','GND'])
        # S10B: clock WR with the SRAM byte. U9 Q0 carries P19 during lookup.
        setp(3,[18,19],['3V3_WR','WR_L'])
        setp(11,[29],['WR_L'])
        pair[7]='T0'
    setp(6,DIP,pair+aux+mode)
    return e

def seq(x):
    t=T.index(x&7)
    a=x>>3&31
    s=a&7
    aux=x>>8&15
    if t==6:
        if s==5:aux=(x>>12&7)<<1
        if s==7:aux=0
        else:aux=(aux&14)|(x>>15)
    if t==7:a=(a+1)&31
    t=(t+1)%8
    ctl=int(t>=2)|int(t!=5)<<1|int(t not in (3,4,5,6))<<2|int(a%8==7 and 4<=t<=6)<<3
    return T[t]|a<<3|ctl<<8|aux<<12

def seq10(x):
    """Slot 7 has its own coding. Preserve all five phase bits until U5 captures."""
    if x>>3&7!=7:
        return seq(x)
    code=x&7
    a=x>>3&31
    aux=x>>8&15
    if code==0:
        # Old P3 still holds bit 19 at the MCLK edge generating LOAD.
        code=4|(x>>12&1)
        ctl=6
    elif code in (4,5):
        code|=2
        ctl=7
    elif code in (6,7):
        code&=3
        ctl=3
    elif code in (2,3):
        code,aux,ctl=1,0,11
    elif aux<3:
        aux+=1
        ctl=(9,11,7)[aux-1]
    else:
        code,aux,ctl=0,0,6
        a=(a+1)&31
    return code|a<<3|ctl<<8|aux<<12

# Modes with no direct nine-chip function are assigned to the host decoder.
extra=[i for i in range(32,64) if i%8!=7]
step_cmd=[i for i in range(96,128) if i%8!=7 and i!=120][:24]
def decode(x):
    a=x&31
    s=a%8
    r=x>>5&31
    d=x>>10&15
    wr=x>>14&1
    out=x>>15&1
    read=not (x>>16&1)
    drive=not (x>>17&1)
    hit=a//8==r//8
    k=r&7
    mode=a+32*out
    if wr and (s!=7 or out):
        if k==6 and d==15:mode=120
        elif hit:
            if k==6 and 4<=d<=11 and s==7:mode=extra[d-4]
            elif k==7 and s==7:mode=extra[8+d]
            elif k==s<7 and d<(4 if s==6 else 8):mode=step_cmd[8*(0 if s==0 else 2 if s==6 else 1)+d]
    valid=not wr and hit and k==s and (drive and not out if s==7 and d&1 else read)
    return mode|(int(valid)<<7)
def alu(x):
    p=x&127
    ci=x>>8&1
    m=x>>12
    s=m&7
    if m==120:return 0
    if m in extra:
        i=extra.index(m)
        return ((p&120)|i) if i<8 else ((p&7)|((i-8)<<3)) if i<24 else p
    if 64<=m<96 or (m>=96 and s==7):
        ch=m>>3&3
        return (15-2*ch)*8+ch if s==7 else (SEED[ch]>>(s*3))&7
    if m<32 and s==7:
        pos=(x>>9&7)|ci<<3|(x>>7&1)<<4
        return waves[32*(p&7)+pos]<<4|p>>3
    if 32<=m<64:return p
    new=None
    if m in step_cmd:
        idx=step_cmd.index(m)
        new=idx&7
        s=[0,1,6][idx//8]
    elif m>=120:return 0
    n=2 if s==6 else 3
    mask=(1<<n)-1
    k=p&mask
    ph=p>>n&mask
    value=ph+k+(ci if s else 0)
    carry=ph&1 if s==6 else value>>n
    return (value&mask)<<n|((new if new!=None else k)&mask)|carry<<7

def build():
    return {'U4_7_015D':(root.parent/'WSG-Phase-R2R-015D/ROM/U4_SST39SF040_015D_R2R_4bit.bin').read_bytes(),
            'U6_7_012':(root.parent/'WSG-Phase-Step-040/ROM/U6_SST39SF040_STEP0-7.bin').read_bytes(),
            'U6_9_10':bytes(map(alu,range(524288))),
            'U10_9_LE':b''.join(struct.pack('<H',seq(i)) for i in range(65536)),
            'U10_10B_LE':b''.join(struct.pack('<H',seq10(i)) for i in range(65536)),
            'U11_10':bytes(map(decode,range(524288)))}
if __name__=='__main__':
    for n in (7,9,10):
        dest=root/str(n)
        dest.mkdir(exist_ok=True)
        (dest/'pins.json').write_text(json.dumps(pins(n),indent=2)+'\n')
    d=root/'ROM-TEST'
    d.mkdir(exist_ok=True)
    hashes=[]
    for name,buf in build().items():
        (d/(name+'.bin')).write_bytes(buf)
        hashes.append(hashlib.sha256(buf).hexdigest()+'  '+name+'.bin')
    (d/'SHA256SUMS.txt').write_text('\n'.join(hashes)+'\n')
