"""Offline only. Use after audit.py."""
from pathlib import Path
import json, csv, wave, math
import numpy as np
root=Path(__file__).resolve().parents[1]/'记录'
with (root/'levels.csv').open() as f:
    rows=list(csv.DictReader(f))
scan={int(r['code']):float(r['L_dBFS']) for r in rows if r['mode'].startswith('scan')}
assert len(scan)==256
steps=[r for r in rows if r['mode']=='stairs']
assert len(steps)==19
with (root/'harmonics.csv').open('w',newline='') as out:
    writer=csv.writer(out)
    writer.writerow(['segment','code','L_peak_Hz','L_fund_dBFS','L_H2to5_dBFS','L_H2to5_rel_dB'])
    p=root/steps[0]['id']
    with wave.open(str(p/'capture.wav')) as f:
        x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2)[:,0]/32768.
    for i,r in enumerate(json.loads((p/'log.json').read_text())):
        y=x[round((r['t']+.05)*48000):round((r['u']-.04)*48000)]
        n=len(y)
        win=np.hanning(n)
        freq=np.fft.rfftfreq(n,1/48000)
        power=2*abs(np.fft.rfft((y-y.mean())*win))**2/(n*(win@win))
        fund=power[(freq>=389)&(freq<=424)].sum()
        peak=freq[np.argmax(power*((freq>=389)&(freq<=424)))] if r['v'] else 405
        h=sum(power[abs(freq-k*peak)<=25].sum() for k in range(2,6))
        db=lambda p:round(10*math.log10(p),2)
        writer.writerow([i,r['v'],round(peak,1) if r['v'] else '',db(fund),db(h),db(h/fund) if r['v'] else ''])
# Horizontal spacing is proportional to octaves of gain code.
X=lambda v:84+760*math.log(v,255)
Y=lambda a:68-6*a
out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 460"><rect width="900" height="460" fill="#0c1523"/><g font-family="Microsoft YaHei,sans-serif" font-size="15" fill="#d8e4f5">',
'<text x="40" y="32" font-size="20">014  ·  音量码与基音电平    /    左声道，各组以 255 为 0 dB</text>']
for a in range(0,-49,-6):
    out.append(f'<path d="M84 {Y(a)}h760" stroke="#334355"/><text x="34" y="{Y(a)+5}">{a}</text>')
for v in [1,2,4,8,16,32,64,128,255]:
    out.append(f'<text x="{X(v)}" y="380" text-anchor="middle">{v}</text>')
out.append(f'<path d="M84 {Y(-20*math.log10(255))}L844 68" stroke="#f8c974" stroke-width="2" stroke-dasharray="6 5"/>')
for v in range(1,256):
    out.append(f'<circle cx="{X(v):.1f}" cy="{Y(scan[v]-scan[255]):.1f}" r="2.3" fill="#7696c9"/>')
for group,color in [(steps[:9],'#32e7bd'),(steps[:9:-1],'#f88db4')]:
    for r in group:
        out.append(f'<circle cx="{X(int(r["code"])):.1f}" cy="{Y(float(r["L_dBFS"])-float(group[0]["L_dBFS"])):.1f}" r="5" fill="none" stroke="{color}" stroke-width="2"/>')
for i,(label,c) in enumerate([('理想线性增益','#f8c974'),('短窗扫档','#7696c9'),('长窗降档','#32e7bd'),('长窗升档','#f88db4')]):
    out.append(f'<text x="{84+i*196}" y="413" fill="{c}">{label}</text>')
out.append('<text x="84" y="440" fill="#a4b8d0">横轴每格约翻倍。零码单列于报告。低电平包含底噪，不能据此反推精确增益。</text></g></svg>')
(root/'curve.svg').write_text(''.join(out),encoding='utf-8')
