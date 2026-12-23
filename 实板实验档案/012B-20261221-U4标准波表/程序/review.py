"""Offline review of 012B. No USB connection."""
from pathlib import Path
import json, hashlib, wave
import numpy as np
from tone import analyse
if not __debug__:raise RuntimeError('no -O')
root=Path(__file__).resolve().parents[1]
p=root/'记录/1797791977281280300'
u4=next((root/'ROM').glob('U4*.bin')).read_bytes()
assert hashlib.sha256(u4).hexdigest()=='26d1387ab046e06ad5395ccf3fb93dcbab93f843163627ccdb5d9d51754477fb'
assert u4[224:256]==bytes([131])*12+bytes([124])*20
assert (p/'initial.txt').read_text()=='FF' and (p/'align.bin').read_bytes()==b'\xff'
assert (p/'final.txt').read_text()=='E0'
with wave.open(str(p/'capture.wav')) as wav:
    assert wav.getparams()[:3]==(2,2,48000)
    data=np.frombuffer(wav.readframes(wav.getnframes()),'<i2').reshape(-1,2)
rows=json.loads((p/'log.json').read_text())
assert [r['step'] for r in rows]==[0,1,2,3,4,2,0]
total=0
for i,r in enumerate(rows):
    n,s=r['n'],r['step']
    assert r['delay']==16 and (n*s)%32==0
    assert (p/f'{i}.bin').read_bytes()==bytes(224+(j*s)%32 for j in range(n))
    total+=n
    if s!=1:continue
    y=data[round((r['t']+.1)*48000):round((r['u']-.08)*48000),0].astype(float)
    z=abs(np.fft.rfft((y-y.mean())*np.hanning(len(y)),524288))
    hz=np.fft.rfftfreq(524288,1/48000)
    f=hz[z.argmax()]
    ratio=max(z[abs(hz-2*f)<2])/max(z)
    print('Step 1 left H2/H1 measured',round(ratio,4),'ideal 37.5% pulse',round(np.cos(3*np.pi/8),4))
print(total,'verified phase bytes plus one alignment byte')
analyse(p)
