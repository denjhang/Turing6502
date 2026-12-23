from pathlib import Path
from csv import DictReader
import json,statistics,math
root=Path(__file__).resolve().parents[1]
old=root.parent/'20261223-021420-S11A-BWV846-SawSine'
def load(d):
    with (d/'events.csv').open() as f:
        return list(DictReader(f))
a,b=load(old),load(root)
fields=[k for k in a[0] if k not in ('start','end','late_ms','update_ms')]
assert len(a)==len(b)==1536
assert all(all(x[k]==y[k] for k in fields) for x,y in zip(a,b))
assert sum(int(r['attacks']).bit_count() for r in b)==740
def stats(rows):
    def perc(d):
        d=sorted(d)
        return {'median':statistics.median(d),'p95':d[math.ceil(.95*len(d))-1],'max':max(d),'over_16_67ms':sum(x>1000/60 for x in d)}
    return dict(late_ms=perc(float(r['late_ms']) for r in rows),host_call_ms=perc(float(r['update_ms']) for r in rows),end_late_ms=perc(round(float(r['late_ms'])+float(r['update_ms']),3) for r in rows))
r=dict(groups=len(b),equal_score_and_register_commands=True,prior_ack_with_capture=stats(a),new_write_only_no_capture=stats(b))
s=json.dumps(r,indent=2)
print(s)
(root/'compare.json').write_text(s)
