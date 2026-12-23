from pathlib import Path
import numpy as np,wave,json,csv
root=Path(__file__).resolve().parents[1]
def audio(p):
    with wave.open(str(p/'capture.wav')) as w:
        assert w.getparams()[:3]==(2,2,48000)
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2)
    t,z=np.loadtxt(p/'capture.csv',delimiter=',').T
    log=json.loads((p/'log.json').read_text())
    l,r=np.interp([log[0]['t']+.12, log[-1]['u']-.12],t,z)
    return x[round(l*48000):round(r*48000)]
def peaks(y):
    frames=np.lib.stride_tricks.sliding_window_view(y[:,0]/32768.,4800)[::1200]
    power=np.abs(np.fft.rfft(frames*np.hanning(4800),axis=1))**2*2/(4800*np.sum(np.hanning(4800)**2))
    a,b=[10*np.log10(power[:,l:r].sum(1).mean()) for l,r in [(27,37),(41,55)]]
    return np.round([a,b,a-b],2)
if __name__=='__main__':
    for path in (next(root.parent.glob('014O-*')),root):
        for row in csv.DictReader((path/'results.csv').open()):
            if row['valid']=='1' and row['key'] in ['G','F','weighted','equal']:
                print(row['key'],row['batch'],peaks(audio(path/'记录'/row['batch'])))
