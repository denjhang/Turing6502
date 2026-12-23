from analysis import *
from phrase import section
def ft(y):
    s=np.abs(np.fft.rfft((y-y.mean())*np.hanning(len(y)),n=12000))[15:2015]
    s=np.linalg.norm(s.reshape(-1,5),axis=1)
    return s/np.linalg.norm(s)
data={}
for mode in ['original','saw','flat']:
    x=audio(p/f'phrase-{mode}.wav')
    D=[]
    for j,g in section('original'):
        if not any(v[2]==37 for v in g.values()) or any(v[3] for v in g.values()):continue
        mid=round((.39+j/60)*48000)
        a=x[mid-6000:mid-1200];b=x[mid+1200:mid+6000]
        D.append(1-ft(a)@ft(b))
    data[mode]=D
    env=np.array([x[j:j+480].std() for j in range(32000,268000,480)])
    print(mode,'cosine change',np.round(D,3),'median',round(np.median(D),4),'rms dB',np.round(np.percentile(db(env),[0,10,50,95]),2),'clips',sum(abs(x)>=32767/32768))
for a,b in [('original','saw'),('saw','flat')]:print(a,b,sum(np.array(data[a])>data[b]),len(data[a]))
with (p/'phrase-changes.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(data.keys());w.writerows(zip(*data.values()))
