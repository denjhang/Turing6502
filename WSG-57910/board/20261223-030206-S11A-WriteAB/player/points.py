from analysis import *
from glob import glob
def runtag(tag):
    for file in sorted(p.glob(tag+'*.wav')):
        x=audio(file)
        rr=list(csv.reader(file.with_suffix('.log').open()))
        for w in sorted(set(row[0] for row in rr)):
            a=[]
            for wave,n,s,e,ok in rr:
                if wave!=w:continue
                y=x[round((float(s)+.03)*48000):round((float(e)-.02)*48000)]
                if len(y)<2400:a.append('X');continue
                win=np.hanning(len(y))
                z=abs(np.sum(win*y*np.exp(-2j*np.pi*np.arange(len(y))*105/48000)))*2/sum(win)
                a.append(('' if int(ok) else '*')+str(round(float(z*10000))))
            print(w,' '.join(a))
if __name__=='__main__':runtag('points')
