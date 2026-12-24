"""S11D R2 U4, Inst16 v3. Replace only the recorder at slot 8."""
from pathlib import Path
from hashlib import sha256
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build import harmonic_table

SOURCE = 'd578ff2f6b91645f953d097e7b1cd8572ad419602d20239dc2a3030f3b8871e7'
DEST = HERE / 'U4_S11D_R2_Inst16_v3_Piano_SST39SF040.bin'


def build():
    base = (HERE.parent/'U4_S11D_R2_Inst16_v2_SST39SF040.bin').read_bytes()
    if len(base)!=524288 or sha256(base).hexdigest()!=SOURCE:
        raise ValueError('Unexpected v2 ROM')
    tables = json.loads((HERE.parent/'waves.json').read_text('ascii'))
    # One static, DC-centred period. More 2nd/3rd harmonic than the EP.
    piano = harmonic_table([1, .56, .34, -.17, .14, -.08, .065, .035])
    tables[8] = dict(name='Acoustic Piano', levels=piano)
    if (len({tuple(t['levels']) for t in tables})!=16 or
            sum(piano)!=240 or min(piano)!=0 or max(piano)!=15):
        raise ValueError('Unexpected waveform or DC offset')
    data=bytearray(base)
    for pos in range(32):
        offset=128+(pos&1)*2048+pos//2
        for high in range(128):
            for mirror in range(8):
                a=high*4096+mirror*16+offset
                data[a]=(base[a]&0xf0)|piano[-pos%32]
    for a,b in enumerate(data):
        slot=((a>>8)&7)|((a>>4)&8)
        phase=2*(a&15)+((a>>11)&1)
        if slot>=8:
            phase=-phase%32
        if (b&15)!=tables[slot]['levels'][phase] or b>>4!=base[a]>>4 or (slot!=8 and b!=base[a]):
            raise ValueError(f'ROM mismatch at {a:05x}')
    DEST.write_bytes(data)
    (HERE/'waves.json').write_text(json.dumps(tables)+'\n',encoding='ascii',newline='\n')
    digest=sha256(data).hexdigest()
    (HERE/'SHA256SUMS.txt').write_text(digest+'  '+DEST.name+'\n',encoding='ascii',newline='\n')
    print(DEST, digest, sum(a!=b for a,b in zip(base,data)), 'changed bytes')


if __name__=='__main__':
    build()
