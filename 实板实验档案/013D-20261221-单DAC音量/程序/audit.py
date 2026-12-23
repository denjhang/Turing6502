"""Offline audit of the actual 013D recordings and all SRAM bytes including short takes."""
import hashlib, json, wave, csv
from pathlib import Path
import numpy as np
import single as s
import trio as w
import measure

def audit():
    summary=[]
    for p in sorted((w.ROOT/'记录').glob('[0-9]*')):
        log=json.loads((p/'log.json').read_text())
        test=next(t for t in ['pilot','solo','bias','chord','steps','alias','decay']
                  if [a[0] for a in (w.pilot() if t=='pilot' else s.rows(t))]==[r['label'] for r in log])
        rows=w.pilot() if test=='pilot' else s.rows(test)
        count=0
        for i,(_,a,_,_) in enumerate(rows):
            read=(p/f'{i}.read').read_bytes()
            if (p/f'{i}.addr').read_bytes()!=a or a!=read[::2] or a!=read[1::2] or log[i]['errors']:
                raise ValueError((p,i))
            count+=len(read)
        restore=(p/'restore.txt').read_text().strip().lower()
        if restore!='b3 -> b3': raise ValueError(restore)
        with wave.open(str(p/'capture.wav')) as f:
            seconds=f.getnframes()/f.getframerate()
        good=seconds>=log[-1]['u']
        if good: measure.measure(p,test)
        summary.append([p.name,test,count,restore,seconds,round(log[-1]['u'],3),good])
    with (w.ROOT/'记录'/'audit.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['id','test','read_bytes','restore','duration','last_send_end','complete'])
        writer.writerows(summary)
    print('total',sum(r[2] for r in summary),'full',sum(r[2] for r in summary if r[-1]))

if __name__=='__main__': audit()
