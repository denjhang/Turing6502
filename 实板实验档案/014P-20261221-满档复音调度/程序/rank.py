import csv,numpy as np
from compare import audio,root
def db(x):return round(float(10*np.log10(max(1e-15,x))),2)
def metrics(path):
    y=audio(path)[:,0].astype('f8')/32768
    def bins(n,stride):
        block=np.lib.stride_tricks.sliding_window_view(y,n)[::stride]
        window=np.hanning(n)
        return abs(np.fft.rfft(block*window,axis=1))**2*2/(n*(window@window))
    spec=bins(960,240)
    base=spec[:,3:100].sum(1).mean()
    top=spec[:,120:360]
    high=top.sum(1).mean()
    # Broadband floor proxy, excludes the loudest spectral lines.
    wide=np.median(top,axis=1)*top.shape[1]
    brief=bins(48,12)[:,6:19].sum(1)
    med=np.median(np.lib.stride_tricks.sliding_window_view(np.pad(brief,40,mode='edge'),81),axis=1)
    excess=np.maximum(0,brief-10*med)
    return dict(mid=db(base),hf_rel=db(high/base),floor_rel=db(wide.mean()/base),burst_rel=db(np.percentile(brief,99.9)/base),excess_rel=db(excess.mean()/base),peak_rel=db(brief.max()/base))
rows=[]
for path in (next(root.parent.glob('014O-*')),root):
    for r in csv.DictReader((path/'results.csv').open()):
        if r['valid']!='1' or r['key'] not in ['A','B','time','duet','shape','S1','T1','R1','R2','S2','T2']:continue
        interval=path/'记录'/r['batch']/'range.txt'
        if interval.exists() and interval.read_text().strip()!='91 4':continue
        m=metrics(path/'记录'/r['batch'])
        rows.append(dict(key=r['key'],batch=r['batch'],hits=r['hits'],**m))
with (root/'rank.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)

