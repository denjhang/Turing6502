"""Offline R4a DQ7 sensitivity. No FTDI or live files. Run python -B timing.py."""
from pathlib import Path
from itertools import product
from hashlib import sha256
import importlib.util
import json
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import five


def replay():
    pins = json.loads((five.R3C/'pins.json').read_bytes())
    assert pins['U4-30'] == 'GROUP'
    pins['U4-30'] = 'DQ7'
    assert {p for p, net in pins.items() if net == 'DQ7'} == {'U4-30','U2-19','U3-18','U6-21'}
    rom = five.reference()
    for u in (6,10):
        filename, = (ROOT/'candidate').glob(f'U{u}_*.bin')
        rom[u] = filename.read_bytes()
    # Independently derive the candidate, so hash comparison catches a different image.
    rom[4] = bytes(v if i & (1<<17) else (v & 240) | 8 for i,v in enumerate(rom[4]))
    rom[6] = bytes((v & 127) | (128 if v & 15 else 0) if i & 0x700 == 0x700 else v
                   for i,v in enumerate(rom[6]))
    print('Independent R4a image SHA256')
    for u in sorted(rom):
        print(f'U{u}', sha256(rom[u]).hexdigest())
    spec = importlib.util.spec_from_file_location('dip', ROOT.parent/'R3b/audit.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.inputs = lambda rev: (pins,rom)
    edges = set()
    for c,group,value in product(range(5),range(5),(0,1,63,64,65,127)):
        b = mod.Bench('R4a')
        b.mem[five.addr(c,5)] = 0xa5
        cmd = 6*group+c+((value & 64)>>1)
        b.hostset(cmd, value&63)
        accepted = False
        for i in range(3*210):
            if i == 5:
                b.hostset(cmd|64,value&63)
            j,f = divmod(i%42,7)
            e = b.e
            clk,step = e['CLK'],e['STEP2']
            assert (e['OE#']==0,e['ADD#']==0,e['WE#']==0) == (f in (1,2),f>=4,f==5)
            assert b.sa(e) == five.addr(i%210//42,j)
            bus = b.tick(False)
            latch = not clk and e['CLK']
            strobe = not step and e['STEP2']
            assert strobe == (j==5 and f==1)
            if f==1:
                assert latch and bus is not None
            if latch:
                edges.add((j,f))
                assert f==1 or (j==5 and f==5 and group==0)
                if f==5:
                    accepted = True
                    assert bus == value | (128 if value & 15 else 0)
        assert accepted == (group==0)
    print('150 sequences, 94500 clocks. U3 CLK rises at end of (j,f):', sorted(edges))
    print('U5 STEP2 rise at end of j5 f1 only. U2 drives f1,f2. U6 drives f4,f5,f6.')
    print('U3 reads U2 at end of f1. In an accepted tone write U3 also captures U6 at')
    print('end of j5 f5 with WE# rising. Playback uses this tone on the next visit.')


def budget():
    # Relative to the launching edge. Treat differential launch/capture skew
    # as adverse, and assign a separate RC estimate to each critical net.
    print('Sensitivity only, ns. No measured margins or guaranteed chip speed grades.')
    print('Assumptions from 11B/audit.py, 11D/corners.py and WSG-57910/timing.py.')
    print('T=250, CQ budget 30, setup 20, adverse skew 10, tAA=100. CS# held low.')
    print('Each line L=5+2.2*50*pF/1000. pF is total load per line, not an added amount.')
    print('OE# falls one clock after the address. Setup at end of f1 is limited by')
    print('max(tAA-T,tOE). At f4 assume U6 address/control valid after one launch delay.')
    print('U6->U3 budget charges 2 clocks from f4 start, U6->WE# fall target uses 1.')
    print('pF  tOE  ROM   U2-U4-U5  U2-U3  U6-U3  U6-before-WEfall')
    T=250
    for pf,oe,flash in product((10,50,100),(35,50,70,100),(70,90,150)):
        line=5+2.2*50*pf/1000
        rd=max(100-T,oe)
        base=T-30-20-10
        print(f'{pf:3d} {oe:4d} {flash:4d} {base-rd-flash-3*line:10.1f}'
              f' {base-rd-2*line:6.1f} {base+T-flash-2*line:6.1f} {base-flash-2*line:9.1f}')
    print('Hold assumptions: no minimum delay credited to bus release or traces.')
    print('U2 OE# release and U6 disable are 1 clock after the respective captures.')
    print('For unchanged address/control and hold<=5, skew<=10: >=',T-5-10,
          'ns to disable. This is not a bound on all contamination paths.')
    print('Independent same-edge paths: U3 Q -> U4 -> U5 at j5 f1; U3 Q -> U6 ->')
    print('U3/U2 at j5 f5. U6 OP7 CY=0 ignores U3 logically. Hazards not excluded.')
    print('Worst-case hold slack = CQmin + contamination - hold - relative skew.')
    print('skew | slack for (CQmin, contamination)=(3,0),(5,3),(10,5), hold=5')
    for skew in (-5,0,5,10):
        print(f'{skew:4d} |', [q+cd-5-skew for q,cd in ((3,0),(5,3),(10,5))])
    print('The new DQ7 branch adds a U4 input comparable to DQ4..6. Its settled U4')
    print('function only changes wave bits. ROM hazards, bus contention, rail drop,')
    print('actual skew, host setup and board parasitics require hardware checks.')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Timing assertions required')
    replay()
    budget()
