"""Offline, 4ms Hann spectral windows, 1ms hop, PCM 48 kHz."""
from pathlib import Path
import wave,json,csv
import numpy as np
root=Path(__file__).resolve().parents[1]
def load(p):
    with wave.open(str(p/'capture.wav')) as w:
        assert w.getparams()[:3]==(2,2,48000)
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2)/32768.
    return x,json.loads((p/'log.json').read_text())
def windows(y):
    frames=np.lib.stride_tricks.sliding_window_view(y,192)[::48]
    win=np.hanning(192)
    f=np.fft.rfftfreq(192,1/48000)
    z=2*abs(np.fft.rfft((frames-frames.mean(axis=1,keepdims=True))*win))**2/(len(win)*(win@win))
    def band(l,h):return 10*np.log10(z[:,(f>=l)&(f<h)].sum(1)+1e-20)
    return band(100,1250),band(2000,6000),band(6000,18000)
def peaks(h, floor=-52):
    # Excursions above +-12 ms moving median and -52dBFS. Group contiguous triggers.
    med=np.median(np.lib.stride_tricks.sliding_window_view(np.pad(h,12,mode='edge'),25),axis=1)
    idx=np.flatnonzero((h-med>10)&(h>floor))
    return [int(s[np.argmax(h[s])]) for s in np.split(idx,np.flatnonzero(np.diff(idx)>6)+1) if len(s)]
def analyze(p,tag):
    x,log=load(p)
    if len(x)/48000-log[-1]['u']<(.5 if tag!='013' else .05): return []
    rows=[]
    for j,r in enumerate(log):
        if r.get('kind')=='move':continue
        name=r['row'][0] if 'row' in r else r['label']
        start=round((r['t']+.05)*48000);end=round((r['u']-.05)*48000)
        for ch in [0,1]:
            y=x[start:end,ch]
            base,mid,h=windows(y)
            idx=peaks(h)
            vals=np.round([np.median(base),np.median(mid),*np.percentile(h,[50,95,99,100]),np.max(abs(y))],2).tolist()
            rows.append([tag,p.name,j,name,ch,len(h),*vals,len(idx),' '.join(str(i+52) for i in idx)])
            if ch==0:print(tag,name,*vals,len(idx),rows[-1][-1][:65])
    return rows
if __name__=='__main__':
    rows=[]

    for p in sorted((root/'记录').iterdir()):
        if (p/'log.json').exists() and (p/'restore.txt').exists() and (p/'capture.wav').exists():
            if (p/'mode.txt').read_text() in ['fall24','rise24']:continue
            rows+=analyze(p,(p/'mode.txt').read_text())
    with (root/'瞬态.csv').open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.writer(out)
        writer.writerow('mode id index name channel frames low_med mid_med high_med high_p95 high_p99 high_max peak excursions event_ms'.split())
        writer.writerows(rows)
