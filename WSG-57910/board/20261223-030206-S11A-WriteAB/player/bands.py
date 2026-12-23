from analysis import *
with open(p/'waves.csv','w',newline='') as f:
    a=csv.writer(f)
    a.writerow(['target','code','wave','read_ok','rms','peak','harmonics_1_to_6_dBFS'])
    for i in range(3):
        tag=f'waves{i}'
        x=audio(p/(tag+'.wav'))
        for hz,v,w,s,e,k,k1,got in csv.reader(open(p/(tag+'.log'))):
            y=x[round((float(s)+.105)*48000):round((float(e)-.04)*48000)]
            assert len(y)>11000
            sp=abs(np.fft.rfft((y-y.mean())*np.hanning(len(y)),n=48000))*4/len(y)
            ns=[round(float(hz)*j) for j in range(1,7)]
            row=[hz,v,w,k==k1 and bytes.fromhex(got)[20]==int(w)*16+int(v),round(db(y.std()),1),np.argmax(sp[90:6200])+90,*[round(db(max(sp[n-6:n+7])),1) for n in ns]]
            a.writerow(row);print(*row)
