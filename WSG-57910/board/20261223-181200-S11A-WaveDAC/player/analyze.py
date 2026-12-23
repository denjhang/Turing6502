"""Offline. Compare corresponding capture windows with separate gain references."""
import csv
import numpy as np
from calibrate import readwav,level,root
def analyze(x,fr):
    win=np.hanning(len(x))[:,None]
    spec=np.abs(np.fft.rfft((x-x.mean(0))*win,n=48000,axis=0))*2/win.sum()
    spec=20*np.log10(np.maximum(spec,1e-10))
    peaks=[]
    for k in range(1,9):
        f=round(fr*k)
        peaks+=list(spec[f-7:f+8].max(0))
    return [level(x),np.sum(abs(x)>=32767/32768),*list(80+spec[80:10001].argmax(0)),*peaks]
def clip(x,r):
    i,j=round((float(r['start'])+.095)*48000),round((float(r['end'])-.045)*48000)
    assert j<=len(x) and j-i>8000
    return x[i:j]
cols=['band_dBFS','clip','peakL_Hz','peakR_Hz']+[f'H{k}_{s}_dBFS' for k in range(1,9) for s in 'LR']
if __name__=='__main__':
    arrays=[]
    with (root/'spectrum.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow(['run','wave','Hz','V',*cols])
        for name,path in [('old',root.parent/'20261223-180121-S11A-DQ4'),('new',root)]:
            data=np.full((2,2,16,len(cols)),np.nan)
            for a,w in enumerate([0,2]):
                for b,fr in enumerate([440,659.255]):
                    p=path/f'v{fr}-{w}'
                    x=readwav(p/'sweep.wav')
                    with (p/'windows.csv').open() as src:
                        for r in csv.DictReader(src):
                            if int(r['wave'])!=w or float(r['hz'])!=fr or int(r['ok'])!=1:continue
                            i=int(r['code'])
                            v=analyze(clip(x,r),fr)
                            data[a,b,i]=v
                            out.writerow([name,w,fr,i,*np.round(v,3)])
            assert np.isfinite(data).all()
            arrays.append(data)
            print(name,'clip',data[:,:,:,1].sum(),'max LR difference H1',np.max(abs(data[:,:,1:,4]-data[:,:,1:,5])))
            print('peaks',data[:,:,1,2:4], 'H1..8 level 1',data[:,:,1,4::2].round(1))
    vals=np.array(arrays)
    db=vals[:,:,:,:,0]
    rel=(db-db[:,:,:,-1:])[:,:,1,:] # 440 Hz saw capture level shifted within sweep
    h=vals[:,:,:,:,4:6].mean(-1)
    relH=(h-h[:,:,:,-1:])[:,:,1,:]
    with (root/'volume.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow(['code','ideal_dB']+[m+r+w for m in ('band_','H1_') for r in ('old_','new_') for w in ('sine','saw')])
        for i in range(16):
            row=[i,round(20*np.log10(i/15),2) if i else '',*rel[:,:,i].round(2).flat,*relH[:,:,i].round(2).flat]
            out.writerow(row)
    print('H2/H1 sine range',[(round(float(t.min()),2),round(float(t.max()),2)) for t in (vals[:,0,:,1:,6:8]-vals[:,0,:,1:,4:6])])



