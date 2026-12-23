"""Read 014D 140ms windows, with older 39ms VMID samples as dots."""
from pathlib import Path
import math,csv,json,wave
import numpy as np
from chord import spectrum
r=Path(__file__).resolve().parents[1]
with (r/'单音.csv').open(encoding='utf-8-sig') as f:data=list(csv.DictReader(f))
def by(tags):
    bins={}
    for d in data:
        if d['mode'] in tags:
            bins.setdefault(int(d['code']),[]).append(float(d['fundamental_380_440']))
    return {k:float(np.mean(v)) for k,v in bins.items()}
a=by(['VMID']);b=by(['down','up']);c=by(['map1','map2']);old=by(['old_map1','old_map2'])
z=np.array([c[k]-old[k] for k in c])
print('map shifts',np.median(z),z.min(),z.max())
print('vmid and gnd',[(k,round(a[k]-a[255],2),round(b[k]-b[255],2)) for k in [1,16,32,64,128,255]])
print('gnd adjusted',[(k,round(c[k]-b[255],2)) for k in [174,184,194,201,211]])
# Select closest mean GND code by the mean fundamental, no reuse of the 39 ms data.
def hf(tags,k):
    return np.mean([float(d['mid_2k_5k']) for d in data if d['mode'] in tags and int(d['code'])==k])
with (r/'配对.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow('VMID_code GND_code VMID_dBFS GND_dBFS diff VMID_mid_rel GND_mid_rel'.split())
    for k in [128,64,32,16,8,4,2,1]:
        j=min(c,key=lambda i:abs(a[k]-c[i]))
        line=[k,j,round(a[k],2),round(c[j],2),round(c[j]-a[k],2),round(float(hf(['VMID'],k)-a[k]),2),round(float(hf(['map1','map2'],j)-c[j]),2)]
        print(line);w.writerow(line)
dots={}
for d in (r/'VMID对照').glob('scan*'):
    with wave.open(str(d/'capture.wav')) as w:x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2)[:,0].astype(float)
    for s in json.loads((d/'log.json').read_text()):
        f,p=spectrum(x[round(48000*(s['t']+.014)):round(48000*(s['t']+.053))])
        dots[s['v']]=float(10*np.log10(p[(f>=360)&(f<=455)].sum()+1e-20))
assert len(dots)==256
out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 630"><rect width="1080" height="630" fill="#101923"/><g font-family="Microsoft YaHei, sans-serif" font-size="17" fill="#dfe9f3">']
X=lambda k:88+k*3.6
Y=lambda db:122-db*7
def label(x,y,s,color='#dfebf6',size=17,anchor='start'):
 out.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}">{s}</text>')
def path(pts,col,width=2,extra=''):
 out.append('<polyline points="'+' '.join(f'{X(k):.1f},{Y(v):.1f}' for k,v in pts)+f'" stroke="{col}" fill="none" stroke-width="{width}" {extra}/>')
def dot(k,db,col,size=4):
 out.append(f'<circle cx="{X(k):.2f}" cy="{Y(db):.2f}" r="{size}" fill="{col}"/>')
aqua='#66e0d2';amber='#ffbf61';muted='#adc1d3'
label(44,42,'双 TLC7524   /   音量码与输出电平',size=26)
label(44,80,'VMID（标称 2.5 V，历史录音）',aqua)
label(380,80,'GND（旋钮调低后）',amber)
label(670,80,'理想线性增益  ·  虚线',muted)
out.append(f'<rect x="{X(174)}" y="122" width="{37*3.6}" height="392" fill="#2c392e"/>')
for k in [0,32,64,96,128,160,192,224,255]:
 path([(k,0),(k,-56)],'#283746',1)
 label(X(k),541,str(k),muted,16,'middle')
for db in range(0,-57,-8):
 path([(0,db),(255,db)],'#364554',1)
 label(73,Y(db)+5,str(db),muted,16,'end')
label(30,103,'dB',muted,14)
path([(k,20*math.log10(k/255)) for k in range(1,256)],'#adbac9',1.8,'stroke-dasharray="6 5"')
for k in sorted(dots):
 if k:dot(k,dots[k]-dots[255],'#397d7d',2.1)
path([(k,a[k]-a[255]) for k in sorted(a) if 1<=k<=128],aqua)
for k in a:
 if k:dot(k,a[k]-a[255],aqua,4.7)
for k in sorted(b):
 if 0<k<172:dot(k,b[k]-b[255],amber,4)
main={k:v for k,v in b.items() if k>=172}
main.update(c)
path([(k,main[k]-b[255]) for k in sorted(main)],amber,2.5)
for k,v in main.items():dot(k,v-b[255],amber)
label(781,460,'174～211',amber,16,'middle')
label(781,484,'包络试用段',amber,16,'middle')
label(44,580,'横轴为 U7 音量码。各组以 255 码为 0 dB，实测点取升降档平均。青色小点为旧版短窗扫档。',muted,16)
label(44,607,'GND 低码区仅画频带读数，可能包含背景与换档尾声。112 码曾过载，本轮跳过该档播放。',muted,16)
(r/'音量对照.svg').write_text(''.join(out)+'</g></svg>',encoding='utf-8')
