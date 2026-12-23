"""Spectral power subtraction only, no synthesis, EQ, normalization or filling."""
from pathlib import Path
import wave,numpy as np
root=Path(__file__).resolve().parents[1]
path=root/'记录'/'1797835575285548100'/'capture.wav'
dst=root/'BWV846-实板录音-减噪.wav'
with wave.open(str(path),'rb') as f:
    fmt=f.getparams()
    assert fmt[:3]==(2,2,48000)
    x=np.frombuffer(f.readframes(f.getnframes()),'<i2').astype(float).reshape(-1,2)
n=8192
step=1024
win=np.hanning(n)
# Include the pre-note idle of the running wave stream. No post-note templates.
bg=x[round(.03*48000):round(.77*48000)]
noise=np.mean([abs(np.fft.rfft(bg[i:i+n]*win[:,None],axis=0))**2 for i in range(0,len(bg)-n+1,step)],axis=0)
noise=.72*noise+.14*(np.vstack([noise[0],noise[:-1]])+np.vstack([noise[1:],noise[-1]]))
pad=np.pad(x,((n,n),(0,0)),mode='reflect')
y=np.zeros_like(pad)
den=np.zeros(len(pad))
m=(len(pad)-n)//step+1
frames=np.lib.stride_tricks.sliding_window_view(pad,n,axis=0)[::step]
for i in range(0,m,160):
    a=max(0,i-2);b=min(m,i+162)
    z=np.fft.rfft(frames[a:b]*win,axis=-1)
    power=np.mean(abs(z)**2,axis=1)
    # Smooth only the power estimate. Preserve each channel's original phase.
    ext=np.pad(power,((2,2),(0,0)),mode='edge')
    est=sum(w*ext[k:k+len(z)] for k,w in enumerate([1,2,3,2,1]))/9
    # Reduce the subtraction near locally prominent spectral lines.
    normal=est/np.maximum(noise.mean(1),1e-18)
    surrounding=np.pad(normal,((0,0),(9,9)),mode='reflect')
    ref=sum(surrounding[:,9+k:9+k+normal.shape[1]] for k in (-9,-8,-7,-6,-5,-4,4,5,6,7,8,9))/12
    prominence=normal/np.maximum(ref,1e-18)
    coeff=2.55/np.clip((prominence/2.5)**1.5,1,24)
    # Bound subtraction at peaks that stand above their local background.
    # Soft cap keeps quieter fundamentals even when the noise estimate is high.
    floor=.02+.26*np.clip((prominence-1.15)/1.8,0,1)
    ratio=np.clip(1-coeff/np.maximum(normal,1e-18),floor,1)
    g=np.sqrt(ratio)
    g=np.pad(g,((1,1),(0,0)),mode='edge')
    g=(g[:-2]+2*g[1:-1]+g[2:])/4
    out=np.fft.irfft(z*g[:,None,:],axis=-1)*win
    for j in range(i,min(m,i+160)):
        t=j*step
        y[t:t+n]+=out[j-a].T
        den[t:t+n]+=win**2
y=y[n:-n]/den[n:-n,None]
assert y.shape==x.shape and np.max(abs(y))<32767
with wave.open(str(dst),'wb') as f:
    f.setparams(fmt)
    f.writeframes(np.rint(y).astype('<i2').tobytes())
with wave.open(str(dst),'rb') as f:
    assert f.getparams()==fmt
    y=np.frombuffer(f.readframes(f.getnframes()),'<i2').astype(float).reshape(-1,2)
print(fmt,'peak',abs(y).max())
for start,end in [(.38,.77),(.06,.22),(73.296,73.588),(0,109.46)]:
    print(start,end,'RMS dBFS',*[round(20*np.log10(np.std(s[round(start*48000):round(end*48000)])/32768),2) for s in [x,y]])
for s in [x,y]:
    q=s[round(73.296*48000):round(73.588*48000),0]
    z=abs(np.fft.rfft(q*np.hanning(len(q)),48000))*4/len(q)/32768
    print('dBFS peak at 221/279/332/590 Hz',np.round(20*np.log10(z[[221,279,332,590]]),1))

