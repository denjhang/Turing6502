"""从记录重算实验 012，不访问 USB，不以 expected 列为判据。"""
import csv
from pathlib import Path
from hashlib import sha256
from collections import Counter

if not __debug__:
    raise RuntimeError('请关闭 -O')
root = Path(__file__).resolve().parent
rom = (root/'ROM/U6_SST39SF040_STEP0-7.bin').read_bytes()
assert sha256(rom).hexdigest() == (root/'ROM/SHA256.txt').read_text().split()[0]
v = 0x80
totals = Counter()
for mode,loops in [('probe',0),('sweep',1),('full',32)]:
    path, = (root/'原始记录').glob(f'step-{mode}-*.csv')
    with path.open(encoding='ascii') as f:
        data = list(csv.DictReader(f))
    assert len(data)==32+54*loops
    rows = iter(data)
    pairs = Counter()
    wrap = 0
    pattern = [1,0,2,4,3,5,6,7]+[0,1,2,3,4,5,6,7,5]*loops
    for i,s in enumerate(pattern):
        k = max(-1,i-8)
        y = 128 + (v-128+s)%32
        assert y == rom[s*256+v]
        stages = [('idle_D',232+s),('ram_latch',v),('rom_no_write',y),('ram_unchanged',v)]
        if k>=0:
            stages.extend([('rom_write',y),('ram_after',y)])
            pairs[v-128,s]+=1
            wrap+=int(y<v)
        for stage,x in stages:
            r = next(rows)
            assert (int(r['k']),int(r['step']),r['stage'])==(k,s,stage)
            assert int(r['read1'],16)==x
            if stage=='idle_D':
                assert r['read2']==''
                totals['D']+=1
            else:
                assert int(r['read2'],16)==x
                totals['C']+=2
        if k>=0:v=y
    if mode=='full':
        assert pairs==Counter({(point,s):1+(s==5) for point in range(32) for s in range(8)})
    totals.update(writes=9*loops,controls=len(pattern),wraps=wrap)
    print(mode, 'writes',9*loops,'wraps',wrap,'distinct pairs',len(pairs),'end',hex(v))
assert v==0x81
print(totals)
