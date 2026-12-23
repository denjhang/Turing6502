from pathlib import Path
import numpy as np, wave,hashlib, json,shutil
root=Path(__file__).resolve().parents[1]
original=next(root.parent.glob("014G-*"))/"记录"/"1797835575285548100"/"index.bin"
def db(x):
    return np.round(20*np.log10(np.maximum(1e-12,x)),3).tolist()
def peaks(wav):
    with wave.open(str(wav)) as w:
        assert w.getparams()[:3]==(2,2,48000)
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)/32768
    pk=abs(x).max(axis=0)
    tp=pk.copy()
    for r in (.25,.50,.75):
        h=np.sinc(np.arange(-24,25)+r)*np.kaiser(49,9)
        for j in range(2):
            tp[j]=max(tp[j],abs(np.convolve(x[:,j],h/h.sum(),'same')).max())
    return dict(seconds=len(x)/48000,peak=db(pk),estimatedPeak4x=db(tp),clips=np.count_nonzero((x>=32767/32768)|(x<=-1),axis=0).tolist(),firstIdle=db(np.std(x[1440:28800],axis=0)))
def audit(p):
    log=json.loads((p/'log.json').read_text())
    a=np.fromfile(p/'index.bin',dtype='u1')
    assert (p/'restore.txt').read_text()=='FF -> ff'
    n=0
    for l in log['log']:
        t=a[n:n+l['count']]
        assert len(t)==l['count'] and hashlib.sha256(np.repeat(t,2).tobytes()).hexdigest()==l['readsha']
        n+=len(t)
    assert n==len(a)
    time,rec=np.loadtxt(p/'capture.csv',delimiter=',').T
    lag=time-rec
    stalls=np.where((lag[5:]-lag[:-5])>.25)[0]
    spans=[]
    for k in stalls:
        if spans and spans[-1][1]>=time[k]-.3:spans[-1][1]=time[k+5]
        else:spans.append([time[k],time[k+5]])
    r=dict(batch=p.name,level=log['level'],slots=n,readbytes=2*n,elapsed=round(log['log'][-1]['u']-log['log'][0]['t'],4),clockgap=round(float(lag[-1]),4),suspectHostSeconds=spans,**peaks(p/'capture.wav'))
    if n==24449600:
        import play; assert np.array_equal(a,play.render(51800,118))
        dst=root/('BWV846-方波-U7-'+str(log['level'])+'-实板原录.wav')
        if not dst.exists():shutil.copyfile(p/'capture.wav',dst)
        assert dst.read_bytes()==(p/'capture.wav').read_bytes()
    print(r)
    (p/'audit.json').write_text(json.dumps(r,indent=2))
if __name__=='__main__':
    for p in sorted((root/'记录').iterdir()):
        if (p/'index.bin').is_file():audit(p)


