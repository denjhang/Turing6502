"""Use the archived LMV358 measurement protocol with explicit S11A selection."""
from pathlib import Path
import sys, json, csv, wave
import numpy as np

board=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(board/'board'/'20261223-221706-S11A-LMV358'/'player'))
import probe as p

def metrics(folder):
    with wave.open(str(folder/'sweep.wav')) as f:
        assert (f.getnchannels(),f.getframerate(),f.getsampwidth())==(2,48000,2)
        audio=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').reshape(-1,2)
    with (folder/'windows.csv').open() as f:rows=list(csv.DictReader(f))
    with (folder/'levels.csv').open('w',newline='') as out:
        a=csv.writer(out)
        a.writerow('wave hz target code peak clips left right rms_db h2_rel'.split())
        for r in rows:
            if not int(r['ok']):continue
            raw=audio[round((float(r['start'])+.095)*48000):round((float(r['end'])-.045)*48000)]
            assert len(raw)>4800
            x=raw.astype(float)/32768
            w,fr,target,code=map(int,r['name'].split('-'))
            win=np.hanning(len(x))
            y=(x-x.mean(axis=0))*win[:,None]
            def fund(freq):
                return abs((np.exp(-2j*np.pi*freq*np.arange(len(y))/48000)[:,None]*y).sum(axis=0))*2/win.sum()
            def db(x):return 20*np.log10(np.maximum(1e-8,x))
            h1=db(fund(fr))
            h2=db(fund(2*fr))
            amp=np.sqrt(np.mean(np.sum(y**2,axis=0)/np.sum(win**2)))
            a.writerow([w,fr,target,code,round(db(abs(x).max()),3),int(((raw==32767)|(raw==-32768)).sum()),*np.round(h1,3),round(db(amp),3),round(np.mean(h2-h1),3)])

if __name__=='__main__':
    group='20261224-S11A-Volume'
    if sys.argv[1]=='--160k':
        group='20261224-S11A-160k'
        sys.argv.pop(1)
    folder=board/'board'/group/sys.argv[1]
    if sys.argv[2]=='--s11a-location':
        plan=json.loads(sys.argv.pop())
        assert sys.argv[3:] == ['26']
        assert all(0<=w<=7 and 100<=fr<1000 and 0<=v<=15 for w,fr,_,v in plan)
        folder.mkdir(parents=True,exist_ok=False)
        (folder/'plan.json').write_text(json.dumps(plan))
        def tests():
            for w,fr,target,v in plan:
                yield f'{w}-{fr}-{target}-{v}',[(round(fr*p.h.M/p.h.FS),0,w,v)]+[(0,0,0,0)]*3
        p.root=folder
        p.tests=tests
        p.h.bench=p.run
        sys.argv.pop(1)
        p.h.main()
    metrics(folder/'probe')
