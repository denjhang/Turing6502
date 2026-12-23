from pathlib import Path
import wave,csv,math,numpy as np,sys
root=Path(__file__).resolve().parents[1]
name='sweep'
if len(sys.argv)>1:root=root/sys.argv[1]
with wave.open(str(root/(name+'.wav')),'rb') as f:
    fs=f.getframerate()
    data=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2).astype(float)
def db(x):return 20*np.log10(np.maximum(1e-9,x))
rows=[]
for r in csv.DictReader((root/(name+'-windows.csv' if name!='sweep' else 'windows.csv')).open()):
    if r['ok']!='1':continue
    freq=float(r['hz'])
    w=int(r['wave'])
    v=int(r['code'])
    x=data[round((float(r['start'])+.095)*fs):round((float(r['end'])-.045)*fs)]
    assert len(x)>.2*fs
    clip=int(np.sum((x>=32767)|(x<=-32768)))
    x=x-x.mean(0)
    win=np.hanning(len(x))
    spec=np.abs(np.fft.rfft(x*win[:,None],n=fs,axis=0))*2/(win.sum()*32768)
    pk=round(freq)-4+spec[round(freq)-4:round(freq)+5,0].argmax()
    levels=db(spec[pk])
    rms=db(x.std(0)/32768)
    top=np.argmax(spec[70:,0])+70
    rows.append([freq,w,v,*levels,*rms,pk,top,clip])
with (root/(name+'-level.csv')).open('w',newline='') as f:
    a=csv.writer(f);a.writerow(['Hz','wave','code','fund_l','fund_r','rms_l','rms_r','peak_near','top','clip']);a.writerows(rows)
for freq,w in sorted(set((r[0],r[1]) for r in rows)):
    q=sorted([r for r in rows if r[:2]==[freq,w]])
    print(freq,w,len(q),'clip',sum(r[-1] for r in q))
    for i in (3,4,5,8):print(i,' '.join(str(round(float(r[i]),1)) for r in q))

