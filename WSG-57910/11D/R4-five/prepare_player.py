"""Assemble the separate R4a Windows player from the pinned, tested R3c release.
No connection to the board or service is made. Run with Python 3 from this checkout.
"""
from pathlib import Path
from hashlib import sha256
import subprocess as sp
from zipfile import ZipFile
from io import BytesIO
import json
import math

HERE = Path(__file__).resolve().parent
BASE = '1b4ae13f348fafdfe41a48631bc8ea13e9a46e63'
OUT = HERE/'player-local'
src = 'WSG-57910/S11A-player/'
waves = 'WSG-57910/11D/R2/YM2163/'
words = json.loads((HERE/'candidate/words.json').read_bytes())
assert [i for i,k in enumerate(words) if k>=0] == [*range(46), *range(64,119)]
for chip, expected in [(4,'f90bb98d3c7ced093d99353b2e7fd15d5dcd7938255c1d87e563fc9821c9e55b'),
                       (6,'a7f4a8a569428396d0be9daca3481211851f125fea8901e7a82676940a834658'),
                       (10,'903ad133b80fa1e522df1112085fde0de16c8597a9dfc9b2fcc91a3f858c083d')]:
    folder = HERE/'R4a/ROM' if chip in (4,6) else HERE/'candidate'
    image, = folder.glob(f'U{chip}_*.bin')
    data = image.read_bytes()
    assert sha256(data).hexdigest() == expected
    if chip == 6:
        for i,w in enumerate(words):
            gate = 128 if i & 15 else 0
            assert data[(i<<12) | 0x700] == i | gate
            assert data[0xf00 | i] == data[0xf80 | i] == i | gate
            for j, op in enumerate((5,6,1,2,3)):
                offset = (i<<12) | (op<<8)
                assert all(data[offset+x]>>4 == (x>>4 if w<0 else (w>>(4*j)) & 15) for x in range(256))

def source(out=OUT):
    keep = ['start.cmd','start-isolated.cmd','build.cmd','test-native.cmd','test-schedule.cmd',
            'style.css','app.js','index.html','inst16-volume.json','volume.json','native']
    files = [src+f for f in keep] + [waves+'waves.json',waves+'Inst16_v3/waves.json']
    archive = sp.check_output(['git','archive','--format=zip',BASE,'--',*files],cwd=HERE.parents[2])
    with ZipFile(BytesIO(archive)) as z:
        for f in z.namelist():
            if f.endswith(('/', '/r3_codes.h','/timed.h','/test_timed.c')):
                continue
            target = out/f.removeprefix('WSG-57910/').replace('S11A-player/','R4-player/')
            target.parent.mkdir(parents=True,exist_ok=True)
            raw = z.read(f)
            target.write_bytes(raw if f.endswith('.cmd') else raw.replace(b'\r\n', b'\n'))
    patch = (HERE/'player.patch').read_bytes().replace(b'\r\n', b'\n')
    sp.run(['git','apply','--no-index','--whitespace=error','-'],
           input=patch,cwd=out/'R4-player',check=True)

def tables(out=OUT):
    player = out/'R4-player'
    header=['// Checked against the R4a U6 image. -1 means no pitch write.',
            'static const int words[128] = {']
    for i in range(0,128,8):
        header.append('    '+', '.join(f'0x{k:05x}' if k>=0 else '     -1' for k in words[i:i+8])+',')
    (player/'native/r4_codes.h').write_text('\n'.join(header+['};','']),encoding='ascii')
    rows=['MIDI,Note,Target_Hz,4MHz_K,4MHz_K_hex,4MHz_Actual_Hz,4MHz_Error_cents']
    step=4000000/210/2**20
    for i in range(128):
        hz=440*2**((i-69)/12)
        name='C C# D D# E F F# G G# A A# B'.split()[i%12]+str(i//12-1)
        k=round(hz/step)
        if 21<=i<=108:
            assert words[i-21 if i<66 else i-2]==k
        rows.append(f'{i},{name},{hz:.7f},{k},0x{k:05X},{k*step:.7f},{1200*math.log2(k*step/hz):.5f}')
    (player/'S11D-R4a-frequency.csv').write_text('\n'.join(rows)+'\n',encoding='ascii')

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    source()
    tables()
    print('R4a offline player source ready:', OUT/'R4-player')
