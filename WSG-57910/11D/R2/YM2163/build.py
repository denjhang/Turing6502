"""Optional U4 only. Approximate the five shapes in YM2163 Fig. 1 at 4 bits."""
from hashlib import sha256
from pathlib import Path
from math import sin, tau
import json

HERE = Path(__file__).resolve().parent
SOURCE = '3ba0ba958d62816597d3d6ec26ce2fd2dc1d9a2aad384e37f1c3004b286dd8c9'
# St shares the ascending ramp. The other four use dedicated slots.
# Quantize the plotted signed levels and keep nominal zero at 8.
TABLES = {
    2: [i//2 for i in range(32)],
    7: [2]*16+[14]*16,
    5: [3]*8+[9]*8+[8]*16,
    3: [0]*8+[11]*8+[8]*16,
    6: [0,0,6,6,8,8,9,9,10,10,15,15]+[8]*20,
}
NAMES = ['Sine','Triangle','Saw / YM Strings','YM Piano','Square','YM Organ',
         'YM Harpsichord','YM Clarinet','Recorder','Violin','Guitar',
         'Pipe Organ','Accordion','Celesta','Electric Piano','Oboe']

# Relative harmonic strengths for single-period transfer tables. No audio
# samples, notes, or envelope timing in this ROM. Keep DC centered.
PARTIALS = [
    [1,.09,.23,.025,.065],
    [1,.70,.55,.27,.36,.24,.13,.19,.08,.10],
    [1,.58,.19,-.18,-.13,.06,.09],
    [1,.57,.11,.37,0,.10,0,.09],
    [1,.23,.59,.47,.20,.32,.09,.07,.12],
    [1,.03,.05,.01,.39,.02,0,.13],
    [1,.42,-.23,.08,0,.04],
    [1,.92,.71,.27,-.16,.09,.12],
]

def harmonic_table(partials):
    samples = [sum(g*sin(tau*(i+.5)*h/32) for h,g in enumerate(partials,1)) for i in range(32)]
    peak = max(map(abs,samples))
    return [round(7.5+7.5*v/peak) for v in samples]


def build():
    base = (HERE.parent/'ROM/U4_S11D_R2_SST39SF040.bin').read_bytes()
    if len(base) != 524288 or sha256(base).hexdigest() != SOURCE:
        raise ValueError('Unexpected base image')
    for slot in (0,1,4):
        TABLES[slot] = [base[(i%2)*2048+slot*256+i//2]&15 for i in range(32)]
    TABLES.update({8+i:harmonic_table(h) for i,h in enumerate(PARTIALS)})
    if len(set(map(tuple,TABLES.values()))) != 16:
        raise ValueError('Duplicate waveform')
    data = bytearray(base)
    for addr, old in enumerate(base):
        slot = ((addr>>8)&7) | ((addr>>4)&8)
        phase = ((addr&15)<<1) | ((addr>>11)&1)
        if slot>=8:phase=(-phase)&31
        data[addr] = (old&0xf0) | TABLES[slot][phase]
    for addr, new in enumerate(data):
        if (new ^ base[addr]) & 0xf0 or (new>>4) != (addr >> ((addr>>12)&7) & 1):
            raise ValueError('RBIT changed')
        if not addr&128 and (addr>>8)&7 in (0,1,2,4) and new != base[addr]:
            raise ValueError('Standard waveform changed')
    for slot, table in TABLES.items():
        for phase in range(32):
            pos = phase if slot<8 else -phase%32
            ix = (pos%2)*2048+(slot%8)*256+pos//2+128*(slot//8)
            for high in range(128):
                for k in range(8):
                    if data[high*4096+ix+k*16]&15 != table[phase]:
                        raise ValueError((slot,phase,high,k))
    dest = HERE/'U4_S11D_R2_Inst16_v2_SST39SF040.bin'
    (HERE/'waves.json').write_text(json.dumps([dict(name=name,levels=TABLES[i]) for i,name in enumerate(NAMES)])+'\n',encoding='ascii', newline='\n')
    dest.write_bytes(data)
    digest = sha256(dest.read_bytes()).hexdigest()
    print(digest, dest.name)
    (HERE/'SHA256SUMS.txt').write_text(digest+'  '+dest.name+'\n', encoding='ascii', newline='\n')


if __name__=='__main__':
    build()
