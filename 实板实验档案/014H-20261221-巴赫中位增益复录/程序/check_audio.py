"""Compare four concurrent pitches with raw capture around two score positions."""
from pathlib import Path
import numpy as np, json,wave
import play
p=next(p for p in sorted((play.root/'记录').iterdir()) if (p/'mode.txt').read_text()=='full')
log=json.loads((p/'log.json').read_text())['log']
t,c=np.loadtxt(p/'capture.csv',delimiter=',').T
with wave.open(str(p/'capture.wav')) as w:
    y=np.frombuffer(w.readframes(w.getnframes()),'<i2')[::2]/32768.
for pos in [0.31,77.48,98.51,113.3,115.0]:
    row=log[int(pos)]
    start=row['t']+(row['u']-row['t'])*(pos-int(pos))
    a,b=np.interp([start,start+.29],t,c)
    keys=[k for lane in play.assign() for x,e,k,v,s in lane if x<=pos<s]
    print('score',pos,'capture',round(a,3),round(b,3),'keys',keys)
    if b-a<.26:continue
    x=y[round(a*48000):round(b*48000)]
    s=abs(np.fft.rfft((x-x.mean())*np.hanning(len(x)),48000))*4/len(x)
    print('band peaks (Hz, dBFS peak)')
    for k in keys:
        f=440*2**((k-69)/12)
        lo=round(f*.947)
        hi=round(f*1.022)
        peak=lo+np.argmax(s[lo:hi])
        print(k, round(f,2),peak, round(20*np.log10(s[peak]+1e-10),2), 'above median', round(20*np.log10((s[peak]+1e-10)/(np.median(s[120:1100])+1e-10)),1))

