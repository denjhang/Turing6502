"""LTspice transient screen from actual contact lists. Hypothesis sweep, not IBIS or qualification."""
from pathlib import Path
import csv,sys,subprocess,os,json,re,itertools,math
from collections import defaultdict
import numpy as np
from audit import audit,read,B,require,run
O=B.parent/'build'/'stress'
O.mkdir(parents=True,exist_ok=True)
exe=Path(os.getenv('LTSPICE',r'D:\Program Files\ADI\LTspice\LTspice.exe'))
# scenario: pF per clip, pF per input, pF/m, nH/m, mOhm/contact, pF adjacent, ohm drive, ns slew, mA load step
cases={'light':(1,3,45,450,10,.15,22,3,1),'mid':(3,6,80,750,35,.5,45,5,3),'heavy':(7,10,120,1100,100,1.5,85,10,7)}
def simulate(name,par):
    clipcap,cp,cm,lm,contact,mutual,rd,tr,ss=par
    pins,wires=read('pins.csv'),read('jumpers.csv')
    grid,body,owner,roots=audit(pins,wires)
    by=defaultdict(dict);nets=defaultdict(list)
    for p in pins:
        by[p['part']][p['pin']]=p
        nets[p['net']].append(p)
    ids={h:'h'+str(i) for i,h in enumerate(sorted(owner))}
    def node(p):return ids[p['hole']]
    def at(u,i):return node(by[u][str(i)])
    deck=['WSG10 contact-level stress '+name,'.options plotwinsize=0 numdgt=7 method=gear reltol=.002']
    add=deck.append
    def dev(t,s):add(f'{t}{len(deck)} {s}')
    def link(a,b,mm):
        m=mm/1000
        dev('L',f'{a} {b} {m*lm+1:.4f}n Rser={2*contact/1000+m*.10:.6f}')
        for pt in (a,b):dev('C',f'{pt} 0 {cm*m*.5:.4f}p')
    clips=defaultdict(list)
    for h in ids:clips[grid[h][2]].append(h)
    for clip,group in clips.items():
        order=sorted(group,key=grid.get)
        for h in order:dev('C',f'{ids[h]} 0 {clipcap/len(order):.5f}p')
        for a,b in zip(order,order[1:]):link(ids[a],ids[b],2.54*math.dist(grid[a][:2],grid[b][:2]))
        match=re.fullmatch(r'([A-D]c)(\d+)([LU])',clip)
        if match:
            n,k,s=match.groups();adj=n+str(int(k)+1)+s
            if adj in clips:dev('C',f'{ids[group[0]]} {ids[clips[adj][0]]} {mutual}p')
    for w in wires:
        a,b=ids[w['a']],ids[w['b']]
        # pi sections per 50 mm to expose edge reflections on long jumpers
        count=math.ceil(int(w['length'])/50)
        for j in range(count):
            z=b if j==count-1 else w['id']+'x'+str(j)
            link(a,z,int(w['length'])/count)
            a=z
    add('Vs vsrc 0 5')
    add('Lsrc vsrc '+at('J5V',1)+' 50n Rser=.08')
    add('Lg '+at('JGND',1)+' 0 50n Rser=.08')
    gft=at('FT','L3')
    add('Vusb vusb '+gft+' 3.3')
    add('Lusb vusb '+at('FT','L1')+' 8n Rser=.1')
    roles={(p['device'],p['signal']):p['direction'] for p in read('../flash/nets.csv')}
    grounds={};supplies={};receivers={};sources={}
    def drive(p,g,v):
        n=p['net'];pt=node(p)
        # Slot 5 capture pattern. SRAM outputs held as a short-term approximation.
        start=15 if n=='CLK' else 35 if n=='OE#' else 55
        moving=n in ('CLK','OE#') or n.startswith(('WAVE','VOL'))
        high=n in ('D3','D5','D6','D7','WR#','CS#','RUN','WE#','DRIVE#','S0','S2',
                   'SYNC_RUN#','NEXT0','NEXT2','NEXT5','NEXT6','NEXT7','S2_6','S2_7',
                   'S1_6','S1_7','RES0','RES1','RES2','RES3','DQ4','DQ5','DQ6','DQ7')
        stim=f'PULSE(0 {v} {start}n {tr}n {tr}n 200n 500n)' if moving else str(v if high else 0)
        dev('V',f'x{pt} {g} {stim}')
        dev('R',f'x{pt} {pt} {rd}')
        sources[n]=pt
    for u,pp in by.items():
        if u.startswith('J'):continue
        if u.startswith('C'):
            dev('C',f'{at(u,1)} {at(u,2)} 100n Rser=.08 Lser=8n')
            continue
        g=gft if u=='FT' else node(next(p for p in pp.values() if p['function']=='GND'))
        v=at('FT','L1') if u=='FT' else node(next(p for p in pp.values() if p['function'] in ('+5V','3V3')))
        grounds[u]=g;supplies[u]=v
        if u!='FT':dev('I',f'{v} {g} PULSE(1m {1+ss}m 35n 3n 3n 12n 300n)')
        for p in pp.values():
            s=p['function'];n=p['net'];pt=node(p)
            if n in ('GND','+5V','3V3','NC'):continue
            dev('C',f'{pt} {g} {cp}p')
            if u=='FT' or u=='X1' or (u=='U5' and s.startswith('IO')) or (roles.get((u,s))=='out' and u not in ('U8A','W9','W10')):
                drive(p,g,3.3 if u=='FT' else 5)
            elif n not in ('IOUT','RFB','WREF'):
                receivers[u+'.'+p['pin']]=(n,pt,g)
    # Approximate current DAC output impedances. No op amp connected.
    for u in ('W9','W10'):
        dev('R',f'{at(u,15)} {grounds[u]} 10k')
        dev('R',f'{at(u,1)} {at(u,16)} 10k')
        dev('R',f'{at(u,1)} {grounds[u]} 10k')
    save=set(grounds.values())|set(supplies.values())|{p for _,p,_ in receivers.values()}
    add('.save '+' '.join('V('+x+')' for x in sorted(save)))
    add('.tran 0 190n 0 .35n')
    add('.end')
    cir=O/(name+'.cir')
    cir.write_text('\n'.join(deck)+'\n','ascii')
    raw=cir.with_suffix('.raw')
    if raw.exists():raw.unlink()
    subprocess.run([str(exe),'-b',cir.name],cwd=O,check=True,timeout=210,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    b=raw.read_bytes()
    code='utf-16le' if b[1]==0 else 'ascii'
    head,dat=b.split('Binary:\n'.encode(code),1)
    header=head.decode(code)
    var=[x.split()[1].lower() for x in header.split('Variables:\n')[-1].splitlines() if x.strip()]
    size=len(var)-1;count=int(re.search(r'No. Points:\s*(\d+)',header)[1])
    assert 'FastAccess' not in header
    typ='<f8' if len(dat)==(8+size*8)*count else '<f4'
    a=np.frombuffer(dat,dtype=[('t','<f8'),('v',typ,(size,))])
    t=abs(a['t'])*1e9
    assert t[-1]>189
    volt={x[2:-1]:a['v'][:,i].astype(float) for i,x in enumerate(var[1:])}
    rows=[]
    for pin,(n,pt,g) in sorted(receivers.items()):
        if n not in sources:continue
        y=volt[pt]-volt[g]
        start=15 if n=='CLK' else 35 if n=='OE#' else 55 if n.startswith(('WAVE','VOL')) else 0
        def crossings(level):
            edges=np.flatnonzero((y[1:]>level)!=(y[:-1]>level))
            return [round(float(t[j]+(level-y[j])*(t[j+1]-t[j])/(y[j+1]-y[j])),3) for j in edges]
        # Screening thresholds only, not part-specific guaranteed trip points.
        edges=crossings(1.5)
        rows.append(dict(net=n,pin=pin,start_ns=start,edges=len(edges),first_ns=edges[0] if edges else None,last_ns=edges[-1] if edges else None,stable2_ns=next((x for x in reversed(crossings(2)) if y[-1]>2),None),min_V=round(float(min(y)),3),max_V=round(float(max(y)),3)))
    with (O/(name+'.csv')).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    power={}
    for u,g in grounds.items():
        y=volt[supplies[u]]-volt[g]
        power[u]=[round(float(min(y)),3),round(float(max(y)),3),round(float(max(abs(volt[g]))),3)]
    summary=dict(case=name,par=par,chips=len(grounds),jumpers=len(wires),segments=len(clips),nodes=len(ids),samples=len(t),pins=len(rows),bad=[r['pin'] for r in rows if r['edges']!=int(r['start_ns']!=0)],rails=power,critical=[r for r in rows if r['net'] in ('CLK','OE#','WE#')])
    (O/(name+'.json')).write_text(json.dumps(summary,indent=2),'ascii')
    print(name,summary['samples'],len(rows),summary['bad'][:10],power['U4B'],flush=True)
if __name__=='__main__':
    run()
    for n in sys.argv[1:] or cases:simulate(n,cases[n])
