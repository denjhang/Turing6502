from pathlib import Path
import json, numpy as np,wave
from audit import peaks
root=Path(__file__).resolve().parents[1]
fs=48000
def take(p,begin):
    r=json.loads((p/'log.json').read_text())
    assert r['level']==255
    log=r['log']
    ticks=np.array([l['t'] for l in log]+[log[-1]['u']])
    time,rec=np.loadtxt(p/'capture.csv',delimiter=',').T
    def locate(u):
        wall=np.interp(u-begin,np.arange(len(ticks)),ticks)
        return int(round(np.interp(wall,time,rec)*fs))
    with wave.open(str(p/'capture.wav')) as w:
        pcm=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).astype(float)
    return pcm,locate
def band(x):
    a=x.mean(axis=1)
    f=np.fft.rfftfreq(len(a),1/fs)
    return np.fft.irfft(np.fft.rfft(a)*((f>185)&(f<2600)),n=len(a))
width=round(.042*fs)
def match(u,v,lo,hi):
    # Match phase in an undamaged overlap near predicted times. Filtering is for alignment only.
    a,b=u;c,d=v
    la,ha=b(lo)-3000,b(hi)+5000
    lc,hc=d(lo)-3000,d(hi)+5000
    x=band(a[la:ha]);y=band(c[lc:hc])
    def moving(z):return np.convolve(z*z,np.ones(width),'valid')
    eng=moving(y)
    best=(-1e8,)
    for tm in np.linspace(lo,hi,48):
        i,j=b(tm)-la,d(tm)-lc
        ref=x[i:i+width]
        chunk=y[j-950:j+950+width]
        cor=np.correlate(chunk,ref,'valid')/np.sqrt((ref@ref+1)*eng[j-950:j+951]+1)
        f=cor-.06*abs(np.arange(len(cor))-950)/950
        k=np.argmax(f)
        best=max(best,(float(f[k]),i+la,int(j+lc+k-950),round(float(tm),5),round(float(cor[k]),4)))
    _,i,j,tm,sim=best
    return i,j,dict(score_at=tm,main_frame=i,insert_frame=j,correlation=sim)
def write(p,x):
    assert abs(x).max()<32767
    with wave.open(str(p),'wb') as w:
        w.setparams((2,2,fs,0,'NONE',''))
        w.writeframes(np.rint(x).astype('<i2').tobytes())
if __name__=='__main__':
    plan=json.loads((root/'edits.json').read_text())
    main=root/'记录'/plan['main']
    base=take(main,0)
    w=(.5-.5*np.cos(np.linspace(0,np.pi,width)))[:,None]
    arr=[];prev=0;report=[]
    for begin,end in plan['ranges']:
        patch=root/'记录'/(root/f'patch{begin}.txt').read_text().strip()
        a=(main/'index.bin').read_bytes()[begin*207200:end*207200]
        assert a==(patch/'index.bin').read_bytes()
        other=take(patch,begin)
        i,j,l=match(base,other,begin+.7,begin+2.2)
        h,k,r=match(base,other,end-2.2,end-.7)
        assert prev<i<h-width and j<k-width
        x=base[0];y=other[0]
        arr.extend([x[prev:i],x[i:i+width]*(1-w)+y[j:j+width]*w,y[j+width:k],y[k:k+width]*(1-w)+x[h:h+width]*w])
        prev=h+width
        report.append(dict(batch=patch.name,start=l,end=r,added_s=(k-j-h+i)/fs))
    arr.append(base[0][prev:])
    dst=root/'BWV846-实板补录拼接.wav'
    write(dst,np.concatenate(arr))
    result=dict(edits=report,**peaks(dst))
    (root/'splice.json').write_text(json.dumps(result,indent=2))
    print(result)

