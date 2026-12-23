from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import csv
p=Path(__file__).resolve().parents[1]
v=list(csv.reader((p/'curves.csv').open()))[1:]
for row in v:
    row[:2]=[row[0]+row[1]]
def mean(name):
    return [float(x)*100 for x in next(row for row in v if row[0]==name)[1:]]
img=Image.new('RGB',(2400,1480),'#101929')
draw=ImageDraw.Draw(img)
def line(a,b,c,w=1):
    draw.line([tuple(i*2 for i in point) for point in (a,b)],fill=c,width=w*2)
def txt(x,y,s,size=18,c='#dae6fa',anchor='lm',bold=False):
    font=ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc',size*2)
    draw.text((x*2,y*2),s,font=font,fill=c,anchor=anchor)
def xy(i,n):return (96+91*(i-4),615-3.5*n)
txt(54,48,'TLC7524   /   同一条数字波形，换参考电压和中心码',29,bold=True)
txt(54,92,'C4  ·  仅 ±2 码    /    每次以第 15 档为 100%    /    浅色虚线表示理想音量',18,'#b7cae0')
colors=['#edb965','#58dfc9','#93b6fe','#d69ef8']
for i,(x,s) in enumerate([(54,'数字输入'),(304,'5 V · 中心 128'),(580,'5 V · 中心 144'),(870,'2.5 V · 中心 160')]):
    line((x,144),(x+29,144),colors[i],4);txt(x+40,144,s,18)
for n in range(0,121,20):
    line(xy(4,n),xy(15,n),'#384b64' if n==100 else '#25364f')
    txt(81,xy(4,n)[1],str(n)+'%',16,'#aec3da','rm')
for i in range(4,16):txt(xy(i,0)[0],640,str(i),17,'#c7daf7','mm')
for k in range(110):
    i=4+k*.1
    line(xy(i,i*100/15),xy(i+.053,(i+.053)*100/15),'#c7d0de',2)
for j,key in enumerate(['digital128','5V128','5V144','2.5V160']):
    pts=[xy(i,n) for i,n in enumerate(mean(key)) if i>=4]
    for a,b in zip(pts,pts[1:]):line(a,b,colors[j],3)
    for x,y in pts:draw.ellipse((2*x-9,2*y-9,2*x+9,2*y+9),fill=colors[j],outline='#131b28',width=2)
txt(53,686,'0～3 档均发送静音码。2.5 V 在中心 128 时满档接近背景，不能可靠归一化，故不绘制。',16,'#b4c6df')
txt(53,715,'实测为整条录音链的基频幅度。5 V 每个中心取四次均值，2.5 V 取两次均值。',16,'#b4c6df')
img.resize((1200,740),Image.Resampling.LANCZOS).save(p/'volume.png')
