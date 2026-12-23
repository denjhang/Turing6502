from cycle import *
import csv
d=OUT.parent
with (d/'comparison.csv').open('w',newline='') as fp:
    w=csv.writer(fp)
    w.writerow(['mode',*range(16)])
    w.writerow(['linear',*(i/15 for i in range(16))])
    with (d/'volume.csv').open() as f:
        for row in csv.DictReader(f):
            if row['run']=='05':
                y=np.array([float(row[str(i)]) for i in range(16)])
                w.writerow(['5V128',*list(y/y[-1])])
    seq=next((d/'05-上一轮对照').glob('levels16-*.input')).read_bytes()
    for p in sorted(OUT.glob('cycle*.json')):
        log=json.loads(p.read_text())
        for j,b in enumerate(log):
            v=b['v']
            r=p.with_suffix('.'+str(j)+'.bin').read_bytes()
            assert r[::2]==r[1::2]==bytes(x+b['mid']-128 for x in seq[2048*v:2048*(v+1)])
        pk,ys=analyze(p)
        for y in ys:w.writerow(['2V5'+str(log[0]['mid']),*list(y)])
