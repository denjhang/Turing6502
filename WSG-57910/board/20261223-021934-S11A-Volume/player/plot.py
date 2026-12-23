from pathlib import Path
import csv, json
root=Path(__file__).resolve().parents[1]
rows=list(csv.DictReader((root/'volume.csv').open()))
codes=json.loads((root/'envelope.json').read_text())['sine']
s=['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="470" viewBox="0 0 900 470"><rect width="900" height="470" fill="#f8fafc"/><g font-family="Microsoft YaHei, sans-serif" fill="#1a3349" font-size="15">']
def text(x,y,t,c='#1a3349',size=15,anchor='start'):
    s.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{c}">{t}</text>')
def X(i):return 87+(i-1)*54
def Y(db):return 100-db*17
text(34,36,'S11A   /   实板音量曲线',size=23)
text(34,64,'80 Hz～10 kHz 交流 RMS  ·  440 Hz 与 659.26 Hz 的 dB 均值  ·  以锯齿 15 档为 0 dB',size=14)
for n in range(0,-17,-2):
    s.append(f'<path d="M 74 {Y(n)} H 865" stroke="#d9e3ea"/>')
    text(64,Y(n)+5,f'{n}',anchor='end')
for i in range(1,16):text(X(i),404,i,anchor='middle')
for col,color,label,x0 in [('saw_rel_dB','#c6541c','锯齿',687),('sine_rel_dB','#09679b','正弦',776)]:
    text(x0,36,'● '+label,color,17)
    xy=[(X(i),Y(float(rows[i][col]))) for i in range(1,16)]
    points=' '.join(f'{x},{y}' for x,y in xy)
    s.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5"/>')
    for i,(x,y) in enumerate(xy,1):
        if i in (codes if col.startswith('sine') else [15]):
            s.append(f'<circle cx="{x}" cy="{y}" r="8" stroke="{color}" fill="none" stroke-width="1.5"/>')
        s.append(f'<circle cx="{x}" cy="{y}" r="3.5" fill="{color}"/>')
text(34,446,'圈出本轮包络用档。0 档单独测得约 −40 dB，未画入。电平含采集链路影响。',size=15)
(root/'volume.svg').write_text(''.join(s)+'</g></svg>',encoding='utf-8')
