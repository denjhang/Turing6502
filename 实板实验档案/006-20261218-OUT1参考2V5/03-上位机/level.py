from bench04 import *
from stream import setup
import json
def run(dev,kind,steps):
    p=OUT/(kind+'-'+str(time.time_ns()))
    meta=[]
    with capture(p.with_suffix('.wav')) as origin:
        time.sleep(.22)
        for i,delta in enumerate([v for step in steps for v in (None,step)]+[None]):
            if delta is None:lo,hi=126,130
            elif kind=='center':lo,hi=128-delta//2,128+(delta+1)//2
            elif kind=='high':lo,hi=128,128+delta
            elif kind=='low':lo,hi=128-delta,128
            else:raise ValueError()
            values=bytes([lo]*16+[hi]*16)*48
            cmd=b''.join(frame(v)+bytes((143,13,0)) for v in values)
            t=time.perf_counter()
            got=send(dev,cmd,len(values)*2)
            end=time.perf_counter()
            if got[::2]!=values or got[1::2]!=values:raise IOError('readback')
            p.with_suffix('.'+str(i)+'.bin').write_bytes(got)
            meta.append(dict(d=delta,lo=lo,hi=hi,t=t-origin,end=end-origin))
        assert send(dev,frame(128),2)==bytes([128,128])
        time.sleep(.20)
    p.with_suffix('.json').write_text(json.dumps(meta))
if __name__=='__main__' and sys.argv[1:2]==['--page03-26']:
    with board() as dev:
        setup(dev)
        run(dev,sys.argv[2],[0,1,2,3,4,5,6,8,8,6,5,4,3,2,1,0])
