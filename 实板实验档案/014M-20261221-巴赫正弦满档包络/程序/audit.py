from pathlib import Path
import numpy as np,json,hashlib,wave,sys
root=Path(__file__).resolve().parents[1]
is_saw=(root/'程序'/'saw.py').exists()
if is_saw:import saw as player
else:import sine as player
fs=168000
p=root/'记录'/sys.argv[1]
phase=np.fromfile(p/'phase.bin','u1')
gain=np.fromfile(p/'gain.bin','u1')
assert phase.size==gain.size==fs*118
base=64 if is_saw else 0
assert min(phase)==base and max(phase)==base+31
notes=sorted((a,k,i,e,v,z) for i,lane in enumerate(player.assign()) for a,e,k,v,z in lane)
codes={key:[] for key in notes}
for j in range(118):
    edges=sorted({j,j+1}|{v for a,k,i,e,vel,z in notes for v in (a,z) if j<v<j+1})
    for l,r in zip(edges,edges[1:]):
        on=sorted([x for x in notes if x[0]<=l<x[5]],key=lambda x:x[2])
        for n,k in enumerate(on):
            ix=np.arange(j*fs+round((l-j)*fs)+n,j*fs+round((r-j)*fs),len(on))
            if len(ix):
                codes[k].append(gain[ix])
rows=[]
for k,items in codes.items():
    v=np.concatenate(items)
    imax=np.argmax(v)
    rises=(np.diff(v[imax:].astype(int))>0).sum()
    rows.append([k[0],k[1],k[2],k[5],int(v.max()),int(v[-1]),int(rises)])
assert len(rows)==740
np.savetxt(p/'envelopes.csv',rows,delimiter=',',fmt=['%.6f','%d','%d','%.6f','%d','%d','%d'],header='on,key,lane,end,peak,final,rises_after_peak',comments='')
r=dict(peak255=sum(q[4]==255 for q in rows),ending0=sum(q[5]==0 for q in rows),rising=sum(q[6]>0 for q in rows),low=int(phase.min()),high=int(phase.max()),slotCount=int(phase.size),medianGain=float(np.median(gain[gain>0])))
print(r)
if (p/'restore.txt').is_file() and (p/'log.json').is_file():
    log=json.loads((p/'log.json').read_text())
    assert len(log)==118
    for i,x in enumerate(log):
        assert i==x['i'] and x['n']==fs
        assert hashlib.sha256(np.repeat(phase[i*fs:(i+1)*fs],2).tobytes()).hexdigest()==x['sha']
    t,a=np.loadtxt(p/'capture.csv',delimiter=',').T
    with wave.open(str(p/'capture.wav')) as w:
        assert w.getparams()[:3]==(2,2,48000)
        y=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)/32768
    db=lambda x:np.round(20*np.log10(np.maximum(1e-8,x)),2).tolist()
    r.update(readBytes=len(phase)*2,restore=(p/'restore.txt').read_text(),transmit=round(log[-1]['u']-log[0]['t'],3),audio=len(y)/48000,clockDiff=round(float(t[-1]-a[-1]),3),clips=np.sum((y>=32767/32768)|(y<=-1),axis=0).tolist(),peak=db(abs(y).max(0)),first8=db(np.std(y[48000:9*48000],axis=0)))
    print(r)
    (p/'report.json').write_text(json.dumps(r,indent=2))

