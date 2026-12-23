import wave,numpy as np,csv,statistics
from pathlib import Path
from collections import defaultdict
p=Path(__file__).resolve().parents[1]
def db(x):return 20*np.log10(np.maximum(x,1e-9))
def audio(file):
    with wave.open(str(file),'rb') as f:return np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2)[:,0]/32768.
def calc(take):
    x=audio(p/(take+'.wav'))
    for tag,s,e,k,p1,p2,err,raw in csv.reader(open(p/(take+'.log'))):
        a=x[round(float(s)*48000):round(float(e)*48000)]
        if len(a)<.94*48000:print('short',take,tag,len(a));continue
        seg=[]
        for i in range(6):
            y=a[round((i/6+.053)*48000):round((i/6+.125)*48000)]
            y=y-y.mean()
            fft=abs(np.fft.rfft(y*np.hanning(len(y)),n=48000))*4/len(y)
            seg.append([db(np.std(y)),db(max(fft[431:450])),db(max(fft[868:892])),np.argmax(fft[200:3000])+200])
        u,v=np.mean(seg[::2],axis=0),np.mean(seg[1::2],axis=0)
        # 20ms moving average to examine low-frequency steps away from harmonics
        lo=np.convolve(a,np.ones(960)/960,mode='valid')[3300:-3300]
        q=a[3600:-3600]
        sp=np.abs(np.fft.rfft((q-q.mean())*np.hanning(len(q)),n=48000))*4/len(q)
        bands=[db(np.linalg.norm(sp[a:b])/np.linalg.norm(sp[200:5000])) for a,b in [(1,150),(410,429),(450,470)]]
        yield [take,tag,*u,*v,db(np.std(lo)),*bands,int(err),sum(abs(q)>=32767/32768)]
if __name__=='__main__':
    stats=defaultdict(list)
    with open(p/'sound.csv','w',newline='') as out:
        a=csv.writer(out);a.writerow('take tag rmsA f1A f2A topA rmsB f1B f2B topB mean20 lowRel lowerRel upperRel err clips'.split())
        for j in range(4):
            for row in calc(f'take{j}'):
                a.writerow(row);stats[row[1]].append(row[2:])
    print('tag rmsA f1A f2A topA rmsB f1B f2B topB mean20 lowRel lowerRel upperRel err clips')
    for k,r in stats.items():print(k,*np.round(np.mean(r,axis=0),1))
