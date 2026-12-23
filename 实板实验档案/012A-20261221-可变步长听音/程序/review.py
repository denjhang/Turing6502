from pathlib import Path
import json
from tone import analyse
p=Path(__file__).resolve().parents[1]/'记录/1797791275532430600'
if not __debug__:raise RuntimeError('no -O')
assert (p/'align.bin').read_bytes()==bytes(range(129,160))
total=0
for j,seg in enumerate(json.loads((p/'log.json').read_text())):
    s,n=seg['step'],seg['n']
    assert (p/f'{j}.bin').read_bytes()==bytes(128+(s*i)%32 for i in range(n))
    assert n*s%32==0
    total+=n
print(total,'matched phase reads plus 31 alignment reads')
analyse(p)
