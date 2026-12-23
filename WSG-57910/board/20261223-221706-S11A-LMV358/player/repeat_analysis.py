from analyze import *
p=root/'repeat'/'probe'
x=readwav(p/'sweep.wav')
with (p/'metrics.csv').open('w',newline='') as f:
 a=csv.writer(f)
 a.writerow(['name','ok',*cols])
 for r in csv.DictReader((p/'windows.csv').open()):
  fr=440 if r['name'].startswith('wave') else 173
  y=clip(x,r)
  v=analyze(y,fr)
  a.writerow([r['name'],r['ok'],*np.round(v,3)])
  print(r['name'],r['ok'],int(v[2]),np.round([v[0],*v[4::2]],1))

