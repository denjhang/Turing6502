from analyze import root,readwav,np,csv,clip
p=root/'gain'
x=readwav(p/'steps.wav')
with (p/'windows.csv').open() as src,(p/'metrics.csv').open('w',newline='') as out:
    a=csv.writer(out)
    a.writerow(['ref','test','level','ok','rms_dBFS','span98','span90','max_abs'])
    for r in csv.DictReader(src):
        y=clip(x,r)
        y=y-y.mean(0)
        v=[round(float(i),5) for i in [10*np.log10((y*y).mean()),np.ptp(np.percentile(y,[1,99])),np.ptp(np.percentile(y,[5,95])),np.max(np.abs(y))]]
        a.writerow([r['ref'],r['test'],r['level'],r['ok'],*v])
        print(r['level'],r['ref'],r['test'],v)

