"""Archive raw captures by playback order. No rendering, trimming or gain."""
from pathlib import Path
import csv,shutil
root=Path(__file__).resolve().parents[1]
dst=root/'分组原录'
dst.mkdir(exist_ok=True)
names={'A':'01-原版-分声部快速换音量','B':'02-锯齿-共用音量对照','shape':'03-锯齿-地址误差反馈','time':'04-锯齿-满档分时','duet':'05-锯齿-满档留空较多','S1':'06-正弦-满档分时','T1':'07-三角-满档分时'}
seen=set()
with (dst/'索引.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f)
    w.writerow(['文件','模式','批次','分析区突发组','采集最大落后秒'])
    for folder in (next(root.parent.glob('014O-*')),root):
        for r in csv.DictReader((folder/'results.csv').open()):
            k=r['key']
            if k not in names or k in seen or r['valid']!='1':continue
            seen.add(k)
            src=folder/'记录'/r['batch']/'capture.wav'
            out=dst/(names[k]+'.wav')
            shutil.copyfile(src,out)
            assert src.read_bytes()==out.read_bytes()
            w.writerow([out.name,k,r['batch'],r['hits'],r['gap']])
assert seen==set(names)
