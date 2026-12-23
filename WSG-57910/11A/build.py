"""Build exactly the four 8-bit 512 KiB S11A images. No USB."""
from pathlib import Path
from hashlib import sha256

BASE = Path(__file__).resolve().parent
ROMS = BASE / 'ROM'
WAVE = (BASE.parent / 'ROM-TEST' / 'U4_7_015D.bin').read_bytes()[:256]
def wave(a):
    # P19..16 are the low nibble of the last phase byte.
    return WAVE[32*((a>>8)&7) + ((a&15)<<1) + ((a>>11)&1)] & 15

def add(a):
    return (a&240) | (((a&15)+((a>>4)&15)+((a>>11)&1))&15)

def main(a):
    q, h = a&255,(a>>8)&63
    t = a>>16
    mode = h>>3 & 3
    ch = q&3
    idx = ((a>>13)&6) | (q>>7)
    # Host idle always disarms. A normal read or write is allowed at T=0.
    # Exit by changing M1 only. At 01 the running engine finishes the frame.
    if mode in (0,2) or (not t and mode==1):
        return (0x68,0x28,0x48)[mode] | (h&3) | ((h&4)<<5)
    if not t:
        # Q=28 at read 0. Raise CLK once, then enter T1 with CLK low.
        return 0x28 if q&16 else 0x38
    if t==7:
        if idx>=5:
            ch=(ch+1)&3
            idx=0
        else:
            idx+=1
        return 0x28 | ch | ((idx&1)<<7)
    # control outputs for the NEXT tick
    if idx==5:
        v=(0,0x28,0x28,0x2c,0x2c,0x38,0x38)[t]
        if t==6 and ch==3 and mode==1:
            v=0x28
    else:
        v=(0,0x38,0x78,0x70,0x50,0x70,0x78)[t]
        if h&4:
            v|=32
    return v | ch | ((idx&1)<<7)

def ext(a):
    t=(a>>13)&7
    clk=(a>>16)&1
    idx=(a>>10)&7
    cy=(a>>8)&1
    p15=(a>>9)&1
    if t==0:
        return 16 if clk else (a>>17)&3
    if t==6:
        cy=int(idx<4 and (a&15)+((a>>4)&15)+cy>=16)
        if idx==3:
            p15=(a>>3)&1
    if t==7:
        if not clk:
            return 0
        idx=(idx+1) if idx<5 else 0
        if idx==0:
            cy=p15=0
        t=0
    return (idx>>1) | (cy<<2) | (p15<<3) | ((t+1)<<4)

def path(u):
    return ROMS / f'U{u}_S11A_SST39SF040.bin'

if __name__=='__main__':
    ROMS.mkdir(exist_ok=True)
    hashes=[]
    for u,func,bits in [(4,wave,12),(6,add,12),(10,main,19),(13,ext,19)]:
        data=bytes(map(func,range(1<<bits))) * (1<<(19-bits))
        assert len(data)==524288
        path(u).write_bytes(data)
        hashes.append(sha256(data).hexdigest()+'  '+path(u).name)
    (ROMS/'SHA256SUMS.txt').write_text('\n'.join(hashes)+'\n',encoding='ascii')
    print(*hashes,sep='\n')

