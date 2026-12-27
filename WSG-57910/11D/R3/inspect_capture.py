"""Read stored WinMM capture only. Peak estimates relative to digital full scale."""
from pathlib import Path
import json
import wave
import numpy as np

def inspect(meta):
    info=json.loads(meta.read_text())
    print(meta.name,info['nominal_Hz'])
    with wave.open(str(meta.with_suffix('.wav'))) as w:
        fs=w.getframerate()
        assert w.getsampwidth()==2 and w.getnchannels()==2
        raw=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').reshape(-1,2)
    for name,cc,s,e in info['windows']:
        x=raw[int((s+.12)*fs):int((e-.08)*fs)]
        print(name,'L/R peak samples',((x==-32768)|(x==32767)).sum(axis=0))
        window=np.hanning(len(x))
        n=2**19
        f=np.fft.rfftfreq(n,1/fs)
        for ch in (0,1):
            db=20*np.log10(2*np.abs(np.fft.rfft(x[:,ch]/32768*window,n))/window.sum()+1e-10)
            def peak(hz,width=3):
                lo=round((hz-width)*n/fs)
                i=lo+db[lo:round((hz+width)*n/fs)].argmax()
                return f[i],db[i]
            levels=[peak(h) for h in info['nominal_Hz']]
            print(' LR'[ch+1], ' '.join('%6.2f/%5.1f'%pair for pair in levels),'scan %8.2f/%5.1f'%peak(4e6/252,35))

if __name__=='__main__':
    for meta in sorted((Path(__file__).parent/'runs').glob('*.json')):
        if not meta.stem.endswith(('-tones','-hold')):
            continue
        inspect(meta)
