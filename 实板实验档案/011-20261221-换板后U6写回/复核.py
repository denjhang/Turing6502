"""核对实验 011 的 CSV，不打开 USB。"""
import csv
from pathlib import Path
from collections import Counter

if not __debug__:
    raise RuntimeError("请勿使用 -O")
root = Path(__file__).resolve().parent
raw = root / '原始记录'
rom = (root / 'ROM/U6_SST39SF040_NEXT32.bin').read_bytes()
def rows(path):
    with path.open(encoding='ascii', newline='') as f:
        return list(csv.DictReader(f))

probes = sorted(raw.glob('probe-*.csv'))
assert len(probes) == 2
for path in probes:
    data = rows(path)
    assert len(data) == 2592
    stages = dict(idle='FF',ram='01',latch='01',ram_hold='01',idle_after_ram='FF',
                  u6_alone='02',u6_sram_selected='02',u6_again='02',idle_after_rom='FF',ram_again='01',end='FF')
    assert Counter(r['stage'] for r in data) == {s:32 if s=='end' else 256 for s in stages}
    assert all(r['C']==stages[r['stage']] and int(r['D'],16)&0xf8==int(r['ctrl'],16) for r in data)
    print(path.name, '2592 samples OK')

files = sorted(raw.glob('writeback-*.csv'))
assert len(files)==3
tags = ['ram_latch','rom_no_write','ram_unchanged','rom_write','ram_after']
total = Counter()
for path,n in zip(files,[32,256,1024]):
    data=rows(path)
    assert len(data)==5*n
    for i in range(n):
        old, new = (1+i)%32, (2+i)%32
        assert rom[old]==new
        total[old]+=1
        for r,tag,v in zip(data[5*i:5*i+5],tags,[old,new,old,new,new]):
            assert int(r['step'])==i and r['stage']==tag
            assert r['read1']==r['read2']==f'{v:02X}', r
    print(path.name, n, 'steps OK, wraps', n//32)
assert total == {i:41 for i in range(32)}
print('1312 writes, 1312 inhibited controls, 13120 bytes, 41 wraps, zero mismatches')
