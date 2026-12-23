"""Offline replay of rate measurements, including rejected captures."""
from speed import OUT,voices,continuous,spectrum,F,np,json,wave,quiet_points
import csv
if not __debug__: raise RuntimeError('run without -O')
rows=[]
for p in sorted(OUT.glob('*-*')):
    if not p.is_dir():continue
    tag=p.name.split('-')[0]
    if tag in ('base','half','rotate'):continue
    log=json.loads((p/'log.json').read_text())
    with wave.open(str(p/'capture.wav')) as w:
        assert w.getparams()[:3]==(2,2,48000)
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    status='short' if len(x)/48000<log[-1]['u'] else 'clip' if (abs(x)>=32767).any() else 'ok'
    for j,l in enumerate(log):
        a=(p/f'{j}.addr').read_bytes()
        r=(p/f'{j}.read').read_bytes()
        assert r[::2]==r[1::2]==a and len(a)==l['n']
        pilot=tag in ('pilot','fastpilot','compact')
        if pilot:assert a==bytes(quiet_points())*(len(a)//32)
        elif tag=='continuous':assert a==continuous()
        else:assert a==voices(l['delay'],l['name'],.50 if tag in ('pair','fast','other') else .74)
        row=dict(take=p.name,part=j,mode=l['name'],delay=l['delay'],status=status,
                 read_bytes=len(r),host_per_sec=round(len(a)/(l['u']-l['t'])))
        if status=='ok':
            y=x[round((l['t']+.07)*48000):round((l['u']-.05)*48000),0]
            hz,z=spectrum(y)
            def peak(low,high):return np.argmax(z*(hz>low)*(hz<high))
            if pilot:
                k=peak(100,9000)
                row.update(tone=round(hz[k],2),inferred_rate=round(32*hz[k]))
            else:
                notes=[peak(f-6,f+6) for f in F]
                ref=max(z[notes])
                for name,k in zip('CEG',notes):
                    row[name]=round(hz[k],2)
                    row[name+'_amp']=round(z[k],1)
                for key,lo,hi in [('old',2338,2348),('band',2000,4000),('upper',800,20000)]:
                    k=peak(lo,hi)
                    row[key+'_Hz']=round(hz[k],2)
                    row[key+'_dBc']=round(20*np.log10(z[k]/ref),2)
        rows.append(row)
        if tag in ('pair','compact','continuous'):print(row)
print('total extra bytes',sum(r['read_bytes'] for r in rows),'rejected audio',len(set(r['take'] for r in rows if r['status']!='ok')))
with (OUT/'speed.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
    w.writeheader()
    w.writerows(rows)
