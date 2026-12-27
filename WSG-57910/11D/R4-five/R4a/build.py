"""S11D R4a. Offline only. Keep the R4 sequencer, U13, five-slot cadence and pitch map."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from random import Random
import re
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import five

HASH = {6: 'e419ceb9530057c5a73f84427803bc6d8c15881b6c55ac7496b2f3cc77fc9018',
        10:'903ad133b80fa1e522df1112085fde0de16c8597a9dfc9b2fcc91a3f858c083d'}
GATE = 1 << 17
MID = 8


def load():
    base = five.reference()
    for u in HASH:
        f, = (HERE.parent/'candidate').glob(f'U{u}_*bin')
        base[u] = f.read_bytes()
        assert sha256(base[u]).hexdigest()==HASH[u]
    pins = json.loads((five.R3C/'pins.json').read_bytes())
    nets = (five.R3C/'EDA/derived.net').read_text(encoding='ascii')
    trace = {}
    for text in re.findall(r'\(\n([^)]+)\)',nets):
        name,*points = text.split()
        for p in points:
            assert p not in trace
            trace[p] = name
    assert trace=={p:n for p,n in pins.items() if n!='NC'}
    assert len(pins)==348
    assert {p for p,n in pins.items() if n=='GROUP'}=={'U2-1','U10-1','U12-19','U4-30'}
    assert {p for p,n in pins.items() if n=='DQ7'}=={'U2-19','U3-18','U6-21'}
    return pins, base


def make(rom):
    u4,u6 = bytearray(rom[4]),bytearray(rom[6])
    for a in range(five.SIZE):
        if not a&GATE:
            u4[a]=(u4[a]&0xf0)|MID
        # Internal op=7 at the tone write-back only. CY=0 accepts the host,
        # CY=1 retains the old parameters and regenerates the same valid flag.
        if (a>>8)&7==7:
            u6[a]=(u6[a]&127)|(128 if u6[a]&15 else 0)
    return {4:bytes(u4),6:bytes(u6)}


def tables(old,new):
    waves=json.loads((five.HERE.parent/'R2/YM2163/Inst16_v3/waves.json').read_bytes())
    for a in range(five.SIZE):
        prev=old[4][a]
        assert prev==old[4][a^GATE]
        assert new[4][a]&240==prev&240
        slot=(a>>8)&7 | (a>>4)&8
        phase=2*(a&15)+(a>>11&1)
        point=waves[slot]['levels'][(-phase if slot>=8 else phase)%32]
        assert new[4][a]&15==(point if a&GATE else MID)
        out=new[6][a]
        if a&0x700==0x700:
            params=(a if a&0x800 else a>>12)&127
            assert out&127==params
            assert bool(out&128)==bool(params&15)
        else:
            assert out==old[6][a]
    for u in (4,6):
        print(f'U{u}: all 524288 bytes checked, {sum(x!=y for x,y in zip(old[u],new[u]))} changed')
    assert old[10]==new[10] and old[13]==new[13]
    return waves


def playback(pins,newpins,base,rom,waves):
    s=spec_from_file_location('pin_replay',five.HERE.parent/'R3b/audit.py')
    m=module_from_spec(s)
    s.loader.exec_module(m)
    m.inputs=lambda rev:(pins,base) if rev=='base' else (newpins,rom)
    addr=five.addr
    class Board(m.Bench):
        def tick(self,check=True):
            c,t=divmod(self.t%210,42)
            j,f=divmod(t,7)
            assert self.sa(self.e)==addr(c,j)
            assert self.control(self.e)==(4 if f in (1,2) else 2 if f==5 else 6)
            assert (self.enable(self.e)==0)==(f>=4)
            prev=len(self.strobes)
            bus=super().tick(False)
            assert (len(self.strobes)>prev)==(t==36)
            if f==5:
                a=self.readers[6](self.e)
                assert ((a>>8&7)==7)==(j==5)
            return bus

        def k(self,c):
            return sum((self.mem[addr(c,j)]>>4)<<(4*j) for j in range(5))

    old,b=Board('base'), Board('gate')
    rng=Random(405)
    ctrl='OE# ADD# WE# CLK STEP2 A2 A3 A4 CY END# ACK GROUP P15'.split()
    for i in range(8192):
        ch=i%5
        slot,pos,vol=i%16,(i//16)%32,i//512
        ph=(pos<<15)|rng.randrange(32768)
        k=((slot>>3)<<19)|rng.randrange(1<<19)
        tone=(slot&7)*16+vol
        for q in (old,b):
            q.hostset((ch+1)%5,0)
            for j in range(5):
                q.mem[addr(ch,j)]=(ph>>(4*j)&15)|((k>>(4*j)&15)<<4)
        old.mem[addr(ch,5)]=tone
        b.mem[addr(ch,5)]=tone|(128 if vol else 0)
        for t in range(42):
            x,y=old.tick(),b.tick()
            if t<35: assert x==y
            assert all(old.e[p]==b.e[p] for p in ctrl)
        expect=waves[slot]['levels'][(-pos if slot>=8 else pos)%32]
        sample=old.strobes[-1][1]
        assert sample==expect*16+vol
        assert b.strobes[-1][1]==(sample if vol else 0x80)
        assert b.k(ch)==old.k(ch)==k
        assert sum((b.mem[addr(ch,j)]&15)<<(4*j) for j in range(5))==(ph+k)%1048576
    print('8192 slots / 344064 clocks: 7680 active samples unchanged, 512 mute samples all W=8 V=0')
    print('13 control lines matched. No changed phase or pitch. 210 clocks/frame, U5 every 42 clocks.')

    b=Board('gate')
    pitches=[0]*5
    tones=[0]*5
    # All 128 host tone values, all five addresses. Full serial readback at
    # both sides of every bank boundary. Check the adjacent voice too.
    for c in range(5):
        key=[71,58,77,64,81][c]
        b.tx(c,1,five.code(key))
        pitches[c]=five.pitch(key)
    for v in range(128):
        for c in range(5):
            value=(v+29*c)&127
            b.tx(c,0,value)
            tones[c]=value|(128 if value%16 else 0)
            assert [b.mem[addr(i,5)] for i in range(5)]==tones
            assert [b.k(i) for i in range(5)]==pitches
            if value%16 in (0,1,15):
                got=sum(b.tx(c,4,120+i)<<i for i in range(8))
                assert got==tones[c],(c,v,got,tones[c])
    print('640 tone transactions, 120 full-byte serial readbacks including gate, no cross-voice changes')

    # Inhibit control: old RAM may power up with bit 7 inconsistent.
    b=Board('gate')
    for c in range(5):
        b.mem[addr(c,5)]=[0x80,0x01,0x70,0xff,0x11][c]
    for _ in range(210): b.tick()
    assert [b.mem[addr(i,5)] for i in range(5)]==[0,129,112,255,145]
    for c in range(5): b.tx(c,0,0)
    for _ in range(420): b.tick()
    assert all(s==128 for _,s in b.strobes[-10:])
    # Negative control for a missing rewire: new U4 still looking at GROUP.
    m.inputs=lambda rev:(pins,rom)
    bad=Board('stale')
    # Wave 4 starts at 15. Sine starts at 8 and would hide the fault.
    for c in range(5):bad.mem[addr(c,5)]=0xcf
    for _ in range(210):bad.tick()
    assert [x>>4 for _,x in bad.strobes[:3]]==[8,8,8]
    assert [x>>4 for _,x in bad.strobes[3:]]==[15,15]
    print('Stale flags corrected after one scan. Negative control (GROUP still on U4-30) blanks CH0-2.')


def main():
    if not __debug__:raise RuntimeError('Run without -O')
    pins,base=load()
    newpins={**pins,'U4-30':'DQ7'}
    out=HERE/'ROM'
    with TemporaryDirectory(dir=HERE) as tmp:
        folder=Path(tmp)
        sums=[]
        rom=base.copy()
        for u,data in make(base).items():
            f=folder/f'U{u}_R4a_5CH_4MHz_Mute8_SST39SF040.bin'
            f.write_bytes(data)
            rom[u]=f.read_bytes()
            digest=sha256(rom[u]).hexdigest()
            sums.append(f'{digest}  {f.name}')
        waves=tables(base,rom)
        playback(pins,newpins,base,rom,waves)
        (folder/'SHA256SUMS.txt').write_text('\n'.join(sums)+'\n',encoding='ascii')
        out.mkdir(exist_ok=True)
        for f in folder.iterdir():f.replace(out/f.name)
    (HERE/'pins.json').write_text(json.dumps(newpins,indent=2)+'\n',encoding='ascii')
    nets={n:sorted(p for p,m in newpins.items() if m==n) for n in sorted(set(newpins.values())-{'NC'})}
    assert len(nets)==90
    (HERE/'candidate.net').write_text(''.join('(\n'+n+'\n'+'\n'.join(pp)+'\n)\n' for n,pp in nets.items()),encoding='ascii')
    print(*sums,sep='\n')
    print('Offline digital results only. No hardware or audio claims for R4a.')


if __name__=='__main__':
    main()
