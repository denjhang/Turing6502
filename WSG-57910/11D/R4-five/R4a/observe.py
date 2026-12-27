"""R4a FT232H. Read requests only, no explicit writes to pitch or tone. Ends with CS# high."""
import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from bench_five import CH, Five, guard, transport,low,HERE
from datetime import datetime
import time,json

def run(location):
    path=HERE/'runs'/(datetime.now().strftime('%Y%m%d-%H%M%S')+'-r4a-observe.jsonl')
    print(path)
    with path.open('x',encoding='utf8') as file:
        def log(row):
            print(json.dumps(row),file=file,flush=True)
            print(row,flush=True)
        log(dict(start=datetime.now().astimezone().isoformat(),board='R4a',location=location,kind='read commands only'))
        with transport(location,fast=True) as tx:
            try:
                guard(tx,log)
                p=Five(tx)
                for i in range(3):
                    data=[[0]*6 for c in CH]
                    for c in (list(CH)[::-1] if i==1 else CH):
                        for j in (range(5,-1,-1) if i==1 else range(6)):
                            data[c][j]=p.read(c,j,range(7,-1,-1) if i==1 else range(8))
                    log(dict(i=i,hex=[' '.join('%02X'%x for x in row) for row in data],K=['%05X'%sum((row[j]>>4)<<(4*j) for j in range(5)) for row in data],phaseBits=['%05X'%sum((row[j]&15)<<(4*j) for j in range(5)) for row in data],transactions=p.count,extra=p.extra,mixed=p.mixed))
                    if i<2:time.sleep(.15)
            finally:
                tx(low(128),0)
                log(dict(stage='deselected',CS=1,REQ=0))

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--r4a-location',type=int,required=True)
    run(ap.parse_args().r4a_location)
