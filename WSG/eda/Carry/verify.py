"""Compare exported Protel nets against independent physical endpoints."""
import csv
import re
import json
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parent
expected, seen = {}, set()
with (root/'pins.csv').open(encoding='utf-8-sig') as f:
    for row in csv.DictReader(f):
        pin = row['part'] + '-' + row['pin']
        if pin in seen:
            raise ValueError(pin)
        seen.add(pin)
        if row['net'] != 'NC':
            expected.setdefault(row['net'], set()).add(pin)
blocks = re.findall(r'^\(\n([^()]+)\n\)$', (root/'WSG10.net').read_text('utf-8-sig'), re.M)
actual = []
for block in blocks:
    name, *pins = block.strip().splitlines()
    if len(set(pins)) != len(pins) or len(pins) < 2:
        raise ValueError(name)
    actual.append(set(pins))
missing = [name for name, pins in expected.items() if actual.count(pins) != 1]
if missing or len(actual) != len(expected):
    raise ValueError((missing, len(actual), len(expected)))
print('PASS', len(actual), 'nets,', sum(map(len, actual)), 'connected,', len(seen), 'pins')
if {'C16-2','R2-2','R1-1','U15-3'} not in actual:
    raise ValueError('U15 reference divider disconnected')

def point(pair):
    return tuple(map(float, pair))

def junctions(sheet):
    ends, dots = Counter(), Counter()
    segments = []
    for obj in sheet['dataStr']['shape']:
        fields = obj.split('~')
        if fields[0] == 'W':
            coords = fields[1].split()
            path = list(zip(map(float, coords[::2]), map(float, coords[1::2])))
            ends.update([path[0], path[-1]])
            segments.extend(zip(path, path[1:]))
        elif fields[0] == 'J':
            dots[point(fields[1:3])] += 1
        elif fields[0] == 'F':
            ends[point(obj.split('^^')[1].split('~'))] += 1
        elif fields[0] == 'LIB' and 'frame_lib' not in obj:
            for pin in obj.split('#@$'):
                if pin.startswith('P~'):
                    ends[point(pin.split('^^')[1].split('~'))] += 1
    for (a,b),(c,d) in segments:
        for x,y in ends:
            if (x-a)*(d-b)==(y-b)*(c-a) and (x-a)*(x-c)+(y-b)*(y-d)<0:
                raise ValueError((sheet['title'], 'split wire at branch', x,y))
    required = Counter({p:1 for p,count in ends.items() if count>=3})
    if required != dots:
        raise ValueError((sheet['title'], 'missing', required-dots, 'extra', dots-required))
    print(sheet['title'], len(required), 'junctions OK')

for page in json.loads((root/'WSG10.json').read_text('utf-8-sig'))['schematics']:
    junctions(page)
