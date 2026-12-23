"""Offline listening comparison. No FT232H or DAC commands."""
import wave
import numpy as np
from pathlib import Path
root=Path(__file__).resolve().parents[1]
table=np.frombuffer(next((root/'ROM').glob('U4_*.bin')).read_bytes()[128:160],dtype='u1').astype(float)
print('peak-to-peak by group:',np.ptp(table.reshape(8,4),axis=1))
with wave.open(str(root/'记录/1797791275532430600/capture.wav')) as f:
    assert f.getparams()[:3]==(2,2,48000)
    f.setpos(round(1.25*48000))
    real=np.frombuffer(f.readframes(38400),'<i2').reshape(-1,2)[:,0].astype(float)
rate=48000
t=np.arange(len(real))/rate
rom=table[np.floor(t*1760).astype(int)%32]
square=np.where((t*440)%1<0.5,1.,-1.)
def segment(v):
    y=v-v.mean()
    y*=0.15/np.sqrt(np.mean(y*y))
    fade=np.linspace(0,1,480)
    y[:480]*=fade
    y[-480:]*=fade[::-1]
    return y
for name,v in zip(['board','ROM only','square'],[real,rom,square]):
    a=np.abs(np.fft.rfft((v-v.mean())*np.hanning(len(v)),rate))
    print(name, '385,440,495 Hz relative dB',np.round(20*np.log10(a[[385,440,495]]/a[440]),1))
gap=np.zeros(14400)
audio=np.concatenate([segment(real),gap,segment(rom),gap,segment(square)])
assert abs(audio).max()<1
with wave.open(str(root/'记录/board-ROM-square.wav'),'wb') as f:
    f.setparams((1,2,rate,0,'NONE','not compressed'))
    f.writeframes(np.rint(audio*32767).astype('<i2').tobytes())
