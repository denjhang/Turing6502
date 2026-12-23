from pathlib import Path
import wave,csv,json,numpy as np
root=Path(__file__).resolve().parents[1]
def readwav(path):
    with wave.open(str(path),'rb') as f:
        assert f.getframerate()==48000
        return np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2).astype(float)/32768
def level(x):
    win=np.hanning(len(x))
    z=np.abs(np.fft.rfft((x-x.mean(0))*win[:,None],axis=0))**2
    freq=np.fft.rfftfreq(len(win),1/48000)
    return float(10*np.log10(2*z[(freq>=80)&(freq<=10000)].sum(0).mean()/len(x)/sum(win**2)))
if __name__=='__main__':
    allv={}
    for w,fr,path in [(0,440,'v440-0'),(2,440,'v440-2'),(0,659.255,'v659.255-0'),(2,659.255,'v659.255-2')]:
        p=root/path
        x=readwav(p/'sweep.wav')
        for r in csv.DictReader((p/'windows.csv').open()):
            if int(r['wave'])!=w or int(r['ok'])!=1:continue
            i,j=round((float(r['start'])+.095)*48000),round((float(r['end'])-.045)*48000)
            allv[w,fr,int(r['code'])]=level(x[i:j])
    assert len(allv)==64
    def vals(i):return [allv[w,fr,i] for w in (2,0) for fr in (440,659.255)]
    ref=np.mean(vals(15)[:2])
    gains=[]
    with (root/'legacy-format.csv').open('w',newline='') as f:
        a=csv.writer(f)
        a.writerow(['code','saw440_dBFS','saw659_dBFS','sine440_dBFS','sine659_dBFS','saw_rel_dB','sine_rel_dB'])
        for i in range(16):
            v=vals(i)
            pair=[round(float(np.mean(r)-ref),2) for r in (v[:2],v[2:])]
            a.writerow([i,*np.round(v,2),*pair]);gains.append(pair[1])
    codes=[]
    for target in [-2.5,-5,-7.5,-10,-15]:
        candidate=min(range(1,16),key=lambda k:abs(gains[k]-target))
        if not codes or gains[candidate]<gains[codes[-1]]-.9:codes.append(candidate)
    (root/'diagnostic-only.json').write_text(json.dumps(dict(saw=15,sine=codes,db=[gains[c] for c in codes]),indent=2))
    print(codes)

