"""After fitting BOTH R4a ROMs and moving U4-30. Exclusive USB access. Resets five voices."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from bench_five import CH, board, step
from zero_volume import SETS, acquire, report


def images():
    for u, expected in [(4,'f90bb98d3c7ced093d99353b2e7fd15d5dcd7938255c1d87e563fc9821c9e55b'),
                        (6,'a7f4a8a569428396d0be9daca3481211851f125fea8901e7a82676940a834658')]:
        image, = (HERE/'ROM').glob(f'U{u}_*.bin')
        if sha256(image.read_bytes()).hexdigest()!=expected:
            raise ValueError(image)


def gates(p, sound):
    notes=SETS['A']
    wanted=[step(n) for n in notes]
    for c in CH:
        p.req(c,5,0x40)
        p.key(c,notes[c])
    tones=[0x40]*5
    p.check('all-closed',wanted,tones)
    if not sound:
        return
    # Exercise both groups. A missing A17 rewire can pass SRAM readback alone.
    for c in (0,3,1,4,2):
        p.audible=True
        try:
            p.req(c,5,0x41)
            tones[c]=0xc1
            p.check(f'CH{c}-open',wanted,tones)
            time.sleep(.40)
        finally:
            p.audible=False
            if not p.fault:
                p.req(c,5,0x40)
        tones[c]=0x40
        p.check(f'CH{c}-closed',wanted,tones)
        time.sleep(.15)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--r4a-location',type=int,required=True)
    ap.add_argument('--sound',action='store_true',help='Also play five short square waves, volume 1')
    a=ap.parse_args()
    images()
    with board(a.r4a_location,'gate','R4a') as p:
        gates(p,a.sound)
    log=acquire(a.r4a_location,'R4a')
    text=report(log)
    log.with_suffix('.txt').write_text(text+'\n',encoding='utf8')
    print(text)
