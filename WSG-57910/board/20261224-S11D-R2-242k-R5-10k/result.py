import csv, wave
import numpy as np
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
d=Path(__file__).resolve().parent
prev=d.parent/'20261224-S11D-R2-242k-rewired'
def measure(path,hz):
    meta=[r for r in csv.DictReader((path/'windows.csv').open()) if r['name'].startswith(f'0-{hz}-')]
    assert len(meta)==16 and all(int(r['ok']) for r in meta)
    rows=sorted([r for r in csv.DictReader((path/'levels.csv').open()) if int(r['hz'])==hz],key=lambda r:int(r['code']))
    assert [int(r['code']) for r in rows]==list(range(16))
    db=np.array([(float(r['left'])+float(r['right']))/2 for r in rows])
    with wave.open(str(path/'sweep.wav')) as f:
        x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2)/32768
    r=next(r for r in meta if r['name'].endswith('-15-15'))
    y=x[round((float(r['start'])+.095)*48000):round((float(r['end'])-.045)*48000)]
    def harmonic(k):
        v=np.hanning(len(y))*np.exp(-2j*np.pi*hz*k*np.arange(len(y))/48000)
        return np.mean(20*np.log10(abs(v@(y-y.mean(axis=0)))))
    print(path.name,hz,'H3 dBc',round(harmonic(3)-harmonic(1),2))
    return db-db[15]
groups=[measure(d/run,hz) for run,hz in [('check',440),('confirm',659),('confirm',523)]]
old=measure(prev/'repeat',440)
avg=np.mean(groups,axis=0)
assert all(np.all(np.diff(g)>0) for g in groups)
def pct(db):return 100*10**(db/20)
print('pct',pct(avg),'span',-avg[1],avg[8]-avg[7],-avg[12])
with (d/'curve.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.writer(f)
    writer.writerow(['Code','440 Hz %','659 Hz %','523 Hz %','Mean %','Mean dB','Previous 440 Hz %'])
    writer.writerows(np.round(np.column_stack([range(16),*map(pct,groups),pct(avg),avg,pct(old)]),4))
im=Image.new('RGB',(980,474),'#fafbfc')
p=ImageDraw.Draw(im)
def label(x,y,s,size=17,color='#172c42',anchor='lm'):
    p.text((x,y),s,font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',size),fill=color,anchor=anchor)
label(32,32,'S11D R2    R5 换回 10 kΩ 前后 · 440 Hz 正弦基波',25)
label(32,70,'各组以 15 档为 100%    ·    0 档为残余基波')
for i in range(0,101,20):
    y=405-2.9*i
    p.line((68,y,938,y),fill='#d4dce4')
    label(59,y,str(i)+'%',15,anchor='rm')
for i in range(16):label(68+i*58,431,str(i),16,anchor='mm')
for x,db,color,title in [(642,old,'#8a6375','更换前'),(780,groups[0],'#006f98','换回 10 kΩ')]:
    label(x,70,title,18,color)
    pts=[(68+i*58,405-2.9*v) for i,v in enumerate(pct(db))]
    p.line(pts,fill=color,width=3)
    for a,b in pts:p.ellipse((a-4,b-4,a+4,b+4),fill=color)
im.save(d/'curve.png')
