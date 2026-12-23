"""Offline readback, independent fundamental amplitudes, envelope and frequency."""
import json
import numpy as np
from trio import audio, ROOT, speed, pilot, sequence

def review(p):
    print(p.name)
    x,log=audio(p)
    if log[0]['label']=='pilot':
        expected=pilot()
    else:
        opt=json.loads((p/'args.json').read_text())
        expected=sequence(opt['mode'],opt['rate'],log[0]['gains'],opt['shape'],opt.get('method','graded'))
    if len(log)!=len(expected):raise ValueError('segment count')
    count=0
    metrics=[]
    for j,r in enumerate(log):
        a=(p/f'{j}.addr').read_bytes()
        b=(p/f'{j}.read').read_bytes()
        if a!=expected[j][1] or len(a)!=r['n'] or b[::2]!=a or b[1::2]!=a: raise ValueError(j)
        count+=len(a)
        if not r['notes']:
            speed(p)
            continue
        y=x[round(48000*r['t']):round(48000*r['u'])]
        def strength(v):
            t=np.arange(len(v))/48000
            win=np.hanning(len(v))
            return np.array([np.abs(np.sum(((v-v.mean(0))*(np.exp(-2j*np.pi*f*t)*win)[:,None]),axis=0))*2/win.sum() for f in r['notes']])
        def measure(start,end):
            return np.median([strength(y[q:q+4608]) for q in range(round(start*48000),round((end-.096)*48000)+1,1152)],axis=0)
        z=y[round(.04*48000):round(.59*48000),0]
        h=np.fft.rfftfreq(262144,1/48000)
        spec=abs(np.fft.rfft((z-z.mean())*np.hanning(len(z)),262144))
        peaks=[h[np.argmax(spec*(abs(h-f)<15))] for f in r['notes']]
        print(r['label'],'Hz',np.round(peaks,2))
        if len(log)==3:
            m=measure(.12,.67)
            metrics.append(m)
            print('amplitude L/R',np.round(m,1).tolist())
        else:
            early=measure(.04,.20)
            late=measure(.88,1.08)
            print('early L/R',np.round(early,1).tolist(),'late L/R',np.round(late,1).tolist(),'change dB',np.round(20*np.log10(late/early),2).tolist())
    if metrics:
        print('half vs mean dB',np.round(20*np.log10(metrics[1]/np.mean(metrics[::2],axis=0)),3).tolist())
    print('slots',count,'matched bytes',2*count,'RAM', (p/'restore.txt').read_text())

if __name__=='__main__':
    for p in sorted((ROOT/'记录').glob('*/log.json')):
        review(p.parent)
