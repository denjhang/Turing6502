from analyze import *
p=root/'repeat'/'probe'
x=readwav(p/'sweep.wav')
curves=[]
for r in csv.DictReader((p/'windows.csv').open()):
 if not r['name'].startswith('wave'):break
 y=clip(x,r)[:,0]
 t=np.arange(len(y))/48000
 a=np.exp(-2j*np.pi*440*t)
 spec=np.array([np.sum(y*a**n*np.hanning(len(y))) for n in range(1,16)])
 curves.append(np.fft.irfft([0,*spec],1024))
for i in (0,2):
 u,v=curves[i:i+2]
 c=np.fft.irfft(np.fft.rfft(u)*np.fft.rfft(v).conj())/(np.linalg.norm(u)*np.linalg.norm(v))
 print(i,c.min(),c.max(),(u[::32]/abs(u).max()*100).round().astype(int))

