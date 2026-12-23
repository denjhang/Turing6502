from digital import Board,host
from capture import capture
from pathlib import Path
import time,sys,random
def measure(tx,audio):
 if not audio:raise ValueError('use --audio')
 uid=str(time.time_ns())
 print(uid)
 with open(uid+'-test.csv','x',newline='') as f:
  b=Board(tx,f)
  b.mute()
  try:
   for ch in channels:
    # keep output muted throughout the 16-level register-only checks
    for vol in range(16):
     seed=bytearray(b.b)
     seed[ch+4]=vol
     b.write(bytes(seed),[ch+4])
    b.mute()
    for tag,cases in [('wave',[(i,1) for i in range(8)]),('vol',[(2,i) for i in (0,1,2,4,2,1,0)])]:
     name=f'{uid}-{ch}-{tag}'
     with capture(Path(name+'.wav')) as origin:
      b.origin=origin
      for i,(wave,v) in enumerate(cases):
       vals=bytearray(b.b)
       vals[ch]=(wave<<5)|(vals[ch]&31)
       vals[ch+4]=v
       b.write(bytes(vals),[ch,ch+4] if i==0 else ([ch] if tag=='wave' else [ch+4]))
       b.run(f'{name}-{wave}-{v}',True,.145)
      b.mute()
      time.sleep(.105)
  finally:b.mute()
 print('RAM cleared and muted')
if __name__=='__main__':
 channels=list(map(int,sys.argv.pop(1)))
 assert set(channels)<=set(range(4))
 host.bench=measure
 host.main()

