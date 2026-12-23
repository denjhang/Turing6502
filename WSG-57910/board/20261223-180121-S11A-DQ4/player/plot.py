from analyze import root,csv
with (root/'volume.csv').open() as f:
    rows=list(csv.DictReader(f))[1:]
lines=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 420" width="920" height="420"><rect width="920" height="420" fill="white"/><g font-family="Segoe UI,Microsoft YaHei,sans-serif" font-size="14" fill="#162e44">']
def txt(x,y,s,c='#162e44',size=14):
    lines.append(f'<text x="{x}" y="{y}" fill="{c}" font-size="{size}">{s}</text>')
txt(24,30,'S11A   /   DQ4 修复前后 · 同波号 15 档为 0 dB',size=19)
txt(610,30,'参考比例', '#657285')
txt(710,30,'修复前', '#b15b10')
txt(810,30,'修复后', '#007671')
for j,name in enumerate(['sine','saw']):
    left=54+j*456
    txt(left,66,['波号 0  ·  正弦指令','波号 2  ·  上升锯齿指令'][j],size=16)
    for db in range(0,-25,-6):
        y=90-db*10
        txt(left-35,y+5,str(db))
        lines.append(f'<path d="M{left} {y}h378" stroke="#dae1e7"/>')
    for i in range(15):txt(left+27*i-5,356,str(i+1))
    for field,c in [('ideal_dB','#657285'),('band_old_'+name,'#b15b10'),('band_new_'+name,'#007671')]:
        points=[(left+i*27,90-10*float(r[field])) for i,r in enumerate(rows)]
        dash='stroke-dasharray="4 4"' if field=='ideal_dB' else ''
        s=' '.join(f'{x},{y}' for x,y in points)
        lines.append(f'<polyline points="{s}" fill="none" stroke="{c}" stroke-width="2" {dash}/>')
        if not dash:
            for x,y in points:lines.append(f'<circle cx="{x}" cy="{y}" r="{4 if "old" in field else 2.6}" fill="{c}"/>')
txt(24,398,'横轴为音量码，纵轴为相对电平。80 Hz 至 10 kHz，440 Hz 与 659.255 Hz 两次测量的 dB 均值。0 档单列。')
(root/'volume.svg').write_text(''.join(lines)+'</g></svg>',encoding='utf8')

