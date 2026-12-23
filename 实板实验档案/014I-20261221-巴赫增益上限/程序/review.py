"""Offline replay audit and reconstruction of ideal, uniformly timed DAC samples."""
import numpy as np
from pathlib import Path
import hashlib,json,wave
import play
root=play.root
def reconstruct(idx,fs):
    # The analog path and USB timing are deliberately excluded.
    samples=play.b.SINE[idx].astype(float)-128
    rate=4*fs
    taps=np.arange(-240,241)
    fc=5200/rate
    h=2*fc*np.sinc(2*fc*taps)*np.kaiser(len(taps),9)
    h/=h.sum()
    padded=np.pad(samples,len(taps)//2)
    result=[]
    for k in range(0,len(samples),rate):
        y=np.convolve(padded[k:k+rate+len(taps)-1],h,'valid')
        result.append(np.interp(np.arange(48000)*rate/48000,np.arange(len(y)),y))
    y=np.concatenate(result)
    with wave.open(str(root/'BWV846-数字重建.wav'),'wb') as w:
        w.setparams((1,2,48000,0,'NONE','not compressed'))
        w.writeframes(np.rint(y*(26000/abs(y).max())).astype('<i2').tobytes())
def analyze(p):
    meta=json.loads((p/'log.json').read_text())
    fs=meta['fs']
    log=meta['log']
    assert (p/'restore.txt').read_text().strip()=='FF -> ff'
    idx=np.fromfile(p/'index.bin',dtype=np.uint8)
    assert np.array_equal(idx,play.render(fs,len(log)))
    for j,r in enumerate(log):
        x=idx[j*fs*4:(j+1)*fs*4]
        assert len(x)==r['count']
        assert hashlib.sha256(np.repeat(x,2).tobytes()).hexdigest()==r['readsha']
    start,end=log[0]['t'],log[-1]['u']
    print(p.name,len(log),len(idx)*2,'read bytes, sec',end-start,'rate',len(idx)/4/(end-start))
    with wave.open(str(p/'capture.wav')) as w:
        pcm=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2)
        print('capture secs',len(pcm)/48000,'clips',np.count_nonzero(abs(pcm.astype(int))>=32767),'peak',np.max(abs(pcm.astype(int))))
    if (p/'capture.csv').is_file():
        t,a=np.loadtxt(p/'capture.csv',delimiter=',').T
        print('host elapsed',t[-1],'captured',a[-1],'gap',t[-1]-a[-1], 'last note margin',len(pcm)/48000-end)
        print('speed range',min(r['rate'] for r in log),max(r['rate'] for r in log))
    if len(log)==118:reconstruct(idx,fs)
if __name__=='__main__':
    for p in sorted((root/'记录').iterdir()):
        if (p/'index.bin').exists():analyze(p)

