import csv,random,time,host
from time import perf_counter as clk
class Board:
 def __init__(self,tx,log):
  self.tx=tx
  self.f=log
  self.w=csv.writer(log)
  self.w.writerow('test wb start duration before after frames_mod32 result'.split())
  self.rd=b''.join(host.get(i) for i in range(8))
  self.origin=clk()
 def write(self,b,indices=(4,5,6,7,0,1,2,3)):
  raw=b''.join(host.put(i,b[i]) for i in indices)
  got=self.tx(raw+self.rd,8)
  self.w.writerow(['set-'+''.join(map(str,indices)),'',clk()-self.origin,0,b.hex(),got.hex(),'',int(got==b)])
  self.f.flush()
  if got!=b:raise IOError((b.hex(),got.hex()))
  self.b=b
 def run(self,label,wb,secs):
  self.tx(host.start(wb)+b'\x81',1)
  t=clk()
  try:time.sleep(secs)
  finally:
   end=clk()
   self.tx(host.stop(wb)+b'\x81',1)
  r=self.tx(self.rd,8)
  n=(r[1]-self.b[1])%32 if wb else 0
  ok=True
  try:host.check(self.b,r,wb)
  except ValueError:
   ok=False
   raise
  finally:
   self.w.writerow([label,int(wb),t-self.origin,end-t,self.b.hex(),r.hex(),n,int(ok)])
   self.f.flush()
  self.b=r
  return n
 def mute(self):
  self.write(bytes(8))
  self.run('mute',False,.004)
def stress(tx,audio):
 rng=random.Random(20261222)
 with open('digital.csv','x',newline='') as f:
  b=Board(tx,f)
  b.write(bytes.fromhex('1f3e5d7c00000000'))
  b.run('dry',False,.2)
  b.run('live',True,.061)
  print('baseline',b.b.hex(),'starting 60s',time.ctime(),flush=True)
  b.run('60s',True,60.013)
  print('after 60s',b.b.hex(),flush=True)
  for j in range(256):
   c=j%4
   vals=bytearray(b.b)
   vals[c]=rng.randrange(256)
   b.write(bytes(vals),[c])
   b.run('random'+str(j),j%4!=3,rng.uniform(.0002,.013))
   if j%32==31:print('random',j+1,flush=True)
  b.mute()
  print('done',time.ctime())
if __name__=='__main__':
 host.bench=stress
 host.main()
