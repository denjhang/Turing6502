from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import csv
p=Path(__file__).resolve().parents[1]
v=list(csv.reader((p/'comparison.csv').open()))[1:]
def mean(name):
    a=[list(map(float,r[1:])) for r in v if r[0].startswith(name)]
    return [100*sum(t)/len(t) for t in zip(*a)]
img=Image.new('RGB',(2400,1480),'#101929')
draw=ImageDraw.Draw(img)
def line(a,b,c,w=1):
    draw.line([tuple(i*2 for i in point) for point in (a,b)],fill=c,width=w*2)
def txt(x,y,s,size=18,c='#dae6fa',anchor='lm',bold=False):
    font=ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc',size*2)
    draw.text((x*2,y*2),s,font=font,fill=c,anchor=anchor)
def xy(i,n):return (105+68*i,615-3*n)
txt(55,49,'TLC7524   /   数字音量与实测基频幅度',30,bold=True)
txt(55,95,'每条曲线把自身的第 15 档定为 100%     ·     目标音高 C4     ·     纵轴为幅度比例',18,'#a9bcd3')
colors=['#9caec5','#ff935e','#4bdbce','#b6a0ff']
for i,(x,s) in enumerate([(58,'理想线性'),(264,'5 V · 中心 128'),(497,'2.5 V · 中心 152'),(733,'2.5 V · 中心 160')]):
    line((x,146),(x+34,146),colors[i],4);txt(x+45,146,s,18)
for n in range(0,141,20):
    line(xy(0,n),xy(15,n),'#384b64' if n==100 else '#24344b')
    txt(90,xy(0,n)[1],str(n)+'%',16,'#aec3da','rm')
for i in range(16):
    x=xy(i,0)[0]
    txt(x,640,str(i),17,'#c7daf7','mm')
for j,key in enumerate(['linear','5V128','2V5152','2V5160']):
    pts=[xy(i,n) for i,n in enumerate(mean(key)) if not(j in (1,2,3) and i<4)]
    for a,b in zip(pts,pts[1:]):line(a,b,colors[j],2 if j==0 else 4)
    for x,y in pts:
        if j:draw.ellipse((2*x-9,2*y-9,2*x+9,2*y+9),fill=colors[j],outline='#131b28',width=2)
txt(55,686,'普通取整时 0～3 档发送相同的静音码，图中省略这些档位的底噪。同组重复取平均。',16,'#b4c6df')
txt(55,715,'2.5 V 以 128 为中心时，满档仍接近底噪，不能可靠归一化，故未绘制。此图只比较 ±2 码的小信号。',16,'#b4c6df')
img.resize((1200,740),Image.Resampling.LANCZOS).save(p/'volume.png')
