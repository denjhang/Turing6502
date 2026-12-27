"""WSG 018 R3c. Offline candidate from the four-voice R2 v3 files. No USB."""
from hashlib import sha256
from pathlib import Path
import json
import tempfile

HERE = Path(__file__).resolve().parent
R2, R3 = HERE.parent/'R2', HERE.parent/'R3'
R3A = R3/'R3a-candidate'
FOUR = {4:'572cb123a9ec87ce77864cc8c85cb364e7a2fded3e0fe28e5bf8ae12c704a521',
        6:'d64a924e84e48a8e326f5f7e51efa9608b56a563ae763f1e14964b3e4486e473',
        10:'557d5d39d7ea66c2195df89592ad1e21393c625c2c757b643b197699c6c49017',
        13:'b796fc3642ffc80eaa4bd485e576b3015b2a7933ec010002c9e5cd424ef53440'}
KEEP6 = 'e417791d3e8ee04f64f8bca4c52998452b401a6ecd1be7ba87da4ac8ef79d75d'
SIZE = 1<<19
CHANGED = (4,10,13)

def load(directory,u,digest=None):
    file, = directory.glob(f'U{u}_*.bin')
    data = file.read_bytes()
    assert len(data)==SIZE
    if digest: assert sha256(data).hexdigest()==digest, file
    return data

def baseline():
    return {u:load(R2/('YM2163/Inst16_v3' if u==4 else 'ROM'),u,digest)
            for u,digest in FOUR.items()}

def pins():
    old = json.loads((R3A/'candidate-pins.json').read_bytes())
    assert old == {**json.loads((R3/'pins.json').read_bytes()),'U4-1':'A2','U4-2':'END#'}
    new = old.copy()
    for source,prior,net,sink in [('U4-19','N_GROUP','NX3','U12-8'),
                                  ('U10-21','N7','N_GROUP','U12-18'),
                                  ('U13-17','NX3','N7','U9-18')]:
        assert old[source]==prior and old[sink]==net
        new[source]=net
        assert list(old.values()).count(net)==2
    assert all(sum(v==net for v in new.values())==2 for net in ('NX3','N_GROUP','N7'))
    return new

def controller(ref,a):
    # Translate a six-voice request to an equivalent R2 local request.
    # The fourth local address is reserved as a guaranteed non-match.
    ch,bank = a&3,a>>18
    j = ((a>>13)&6)|((a>>7)&1)
    if ch==3 or j>=6: return 104|(bank<<7)
    op,voice=divmod((a>>8)&31,6)
    cmd=((5,6,3,4,7,7) if a&8192 else (5,6,0,1,2,7))[op]
    local=voice%3 if voice//3==bank else 3
    r2=ref[(a&0x3e0ff)|(cmd<<10)|(local<<8)]
    wrap=j==5 and ch==2 and not a&65536
    # R2 local address 2 -> 3 becomes 2 -> 0 of the other bank.
    return (r2 & (124 if wrap else 127)) | ((bank^wrap)<<7)

def images():
    r=baseline()
    w,n,z=bytearray(SIZE),bytearray(SIZE),bytearray(SIZE)
    for a in range(SIZE):
        # At odd digit ends copy U3 Q3. Only the j3 value is consumed:
        # it survives j4 and is sampled at j5 f1, before the j5 update.
        src=3 if (a&0x50000)==0x40000 else 11
        w[a]=(r[4][a&32767]&31)|(((a>>src)&1)<<5)
        n[a]=controller(r[10],a)
        j=(a>>10)&7
        a2=((j&1)^int(not a&8192)) if j<6 else 0
        z[a]=(r[13][a]&247)|(a2<<3)
    return {4:bytes(w),6:load(R3/'ROM-Inst16-v3',6,KEEP6),10:bytes(n),13:bytes(z)}

def build():
    if not __debug__: raise RuntimeError('Assertions required')
    rom=images()
    target=pins()
    from verify import check
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        stage=Path(tmp)
        (stage/'pins.json').write_text(json.dumps(target,indent=2)+'\n',encoding='utf8')
        (stage/'ROM').mkdir()
        lines=[]
        for u in CHANGED:
            name=f'U{u}_WSG018_R3c_6CH_4MHz_Inst16v3_SST39SF040.bin'
            (stage/'ROM'/name).write_bytes(rom[u])
            lines.append(f'{sha256(rom[u]).hexdigest()}  {name}')
        (stage/'ROM'/'SHA256SUMS.txt').write_text('\n'.join(lines)+'\n',encoding='ascii')
        check(stage)
        (HERE/'ROM').mkdir(exist_ok=True)
        for f in (stage/'ROM').iterdir(): f.replace(HERE/'ROM'/f.name)
        (stage/'pins.json').replace(HERE/'pins.json')
        print(*lines,sep='\n')
        print('U6 retained from R3, SHA256',KEEP6)

if __name__=='__main__': build()
