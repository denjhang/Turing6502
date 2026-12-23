from pathlib import Path
import datetime,hashlib,csv,subprocess,sys,collections
if __name__ != '__main__' or sys.argv[1:] != ['--powered-bus-zero']:
 raise SystemExit("Only with main board powered, U9-4 grounded with ROM disconnected, C7=U12-11, U11-3 open. Pass --powered-bus-zero.")
import os
os.chdir(Path(__file__).resolve().parents[2]/'WSG')
d=Path('../docs/bench-20261218');r=d/'raw'
a=list(csv.DictReader((d/'manifest.csv').open()))
checks={z['name']:z['sha256'] for z in a}
src='replaceidle-031101'
tag=datetime.datetime.now().strftime('buszero-%H%M%S')
p=r/(tag+'.py')
orig=r/(src+'.py')
assert hashlib.sha256(orig.read_bytes()).hexdigest()==checks[orig.name]
s=orig.read_text().replace(src,tag).replace('C4=U9-4 WB1','C4=U9-4 grounded, U8-14 disconnected').replace('range(128):','range(256):')
assert 'C6=U9-1 DRIVE# C5=U9-11 MARK' in s and tag in s and 'b.write(' not in s and 'b.reset(' not in s
with p.open('x') as f:f.write(s)
with p.with_suffix('.log').open('x') as f:rc=subprocess.run([sys.executable,str(p)],stdout=f,stderr=subprocess.STDOUT).returncode
print(tag,rc)
if rc:print(p.with_suffix('.log').read_text()[-600:])
with (d/'manifest.csv').open('a',newline='') as f:
 for b in sorted(r.glob(tag+'*')):
  x=b.read_bytes()
  csv.writer(f).writerow([b.name,datetime.datetime.fromtimestamp(b.stat().st_mtime).isoformat(),len(x),hashlib.sha256(x).hexdigest()])
a=list(csv.DictReader((d/'manifest.csv').open()))
assert all(hashlib.sha256((r/z['name']).read_bytes()).hexdigest()==z['sha256'] for z in a)
print(len(a))
with (d/(tag+'.csv')).open('x',newline='') as t:
 w=csv.writer(t);w.writerow(['capture','block','DRIVE_MARK','both0','Qlow_WBhigh','Qhigh_WBlow','both1'])
 for b in [r/'isoQ1-032359-idle.bin',r/(tag+'-idle.bin')]:
  if not b.exists():continue
  x=b.read_bytes()
  c=collections.Counter();triples=collections.Counter();dbl=collections.Counter();per=[]
  for i in range(0,len(x),512):
   z=[v>>4 for v in x[i:i+512]]
   g=collections.Counter(z);c.update(g)
   for j in range(4):
    w.writerow([b.name,i//512,format(j,'02b'),g[2*j],g[2*j+1],g[8+2*j],g[9+2*j]])
   per.append((g[2]+g[3],g[10]+g[11]))
   for u,v,m in zip(z,z[1:],z[2:]):
    if (u&6,v&6,m&6)==(4,6,2):triples[u&1,v&1,m>>3]+=1
    if (u&6,v&6)==(2,2):dbl[u>>3,v>>3]+=1
  print(b.name,sorted(c.items()),triples,dbl,'blocks with low/high',sum(l>0 for l,h in per),sum(h>0 for l,h in per))
