from analyze import root,clip,readwav,analyze,cols,np,csv
p=root/'probe'
x=readwav(p/'sweep.wav')
with (p/'windows.csv').open() as src,(p/'metrics.csv').open('w',newline='') as dest:
    out=csv.writer(dest)
    out.writerow(['name','ok',*cols,'11905Hz_L','11905Hz_R','peak_abs'])
    for r in csv.DictReader(src):
        y=clip(x,r)
        v=analyze(y,440)
        win=np.hanning(len(y))[:,None]
        z=np.abs(np.fft.rfft((y-y.mean(0))*win,n=48000,axis=0))*2/win.sum()
        db=20*np.log10(z[11890:11920].max(0))
        out.writerow([r['name'],r['ok'],*np.round(v,3),*db.round(3),abs(y).max()])
        print(r['name'],r['ok'],np.round([v[0],v[4],v[6],db[0],abs(y).max()],2))
