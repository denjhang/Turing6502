"""Second pass, independent of layout.py. All electrical unions use copper and wire ends."""
from pathlib import Path
from collections import defaultdict, Counter
import csv, hashlib, json, math
B=Path(__file__).resolve().parent
def read(name):
    with (B/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def require(ok,*args):
    if not ok:raise ValueError(*args)
def geometry():
    # Independent MB-102 numbering. Check the imported mesh against this grid.
    table={}
    for i,b in enumerate('DCBA'):
        for j,r in enumerate('jihgfedcba'):
            for k in range(1,64):
                table[f'{b}.{r}{k}']=(k,round(22.4*i+5.01+j+2*(j>=5),2),b+'c'+str(k)+('U' if j<5 else 'L'))
        for r,y in [('T+',1.25),('T-',2.25),('B+',18.77),('B-',19.77)]:
            for k in range(1,51):
                table[f'{b}.{r}{k}']=(k+2+(k-1)//5,round(22.4*i+y,2),b+r+('L' if k<=25 else 'R'))
    return table
def audit(pins,wires):
    grid=geometry()
    require(len(grid)==len({v[:2] for v in grid.values()})==3320,'bad coordinates')
    body={};owner={};coords={};parent={v[2]:v[2] for v in grid.values()}
    def clip(h):return grid[h][2]
    def root(h):
        v=clip(h)
        while parent[v]!=v:v=parent[v]
        return v
    def take(h,who):
        require(h in grid,'unknown',h)
        require(h not in owner,'overlap',h,who,owner.get(h))
        require(h not in body,'blocked',h,body.get(h))
        point=grid[h][:2]
        require(point not in coords,'coordinate',point)
        owner[h]=coords[point]=who
    bypart=defaultdict(dict)
    for p in pins:
        u=p['part'];n=p['pin']
        require(n not in bypart[u],'duplicate pin',u,n)
        bypart[u][n]=p
    def block(h,u):
        require(h not in body,'package collision',u,h)
        body[h]=u
    for u,pp in bypart.items():
        if u=='FT':
            for x in range(1,16):
                for r in 'bcdefgh':
                    if r not in 'bh' or not 3<=x<=13:block(f'A.{r}{x}',u)
            for prefix,r in [('L','b'),('R','h')]:
                for i in range(1,12):require(pp[prefix+str(i)]['hole']==f'A.{r}{i+2}','module',i)
        elif u.startswith(('U','W','X')):
            n={'SST39SF040':32,'CY62256N':28,'TLC7524':16,'4 MHz':14}.get(pp['1']['model'],20)
            wide=pp['1']['model'] in ('SST39SF040','CY62256N','74LVC245','4 MHz')
            b,addr=pp['1']['hole'].split('.')
            for k in range(n//2):
                x=int(addr[1:])+k
                if wide:
                    for r in 'efg':block(f'{b}.{r}{x}',u)
                for r,j in zip('dh' if wide else 'ef',(k+1,n-k)):
                    h=f'{b}.{r}{x}'
                    if u=='X1' and j not in (1,7,8,14):block(h,u)
                    else:require(pp[str(j)]['hole']==h,'pin alignment',u,j,h)
        elif u.startswith('C'):
            require(pp['1']['model']=='100n' and pp['1']['hole'][2]=='j' and pp['2']['hole'][2:4]=='T-','cap span',u)
        else:require(u in ('JOUT','JFB','J5V','JGND'),'unexpected part',u)
    for p in pins:take(p['hole'],p['part']+'.'+p['pin'])
    require(len({w['id'] for w in wires})==len(wires),'wire id')
    for w in wires:
        a,b=w['a'],w['b']
        for end in (a,b):take(end,w['id'])
        require(clip(a)!=clip(b),'same clip',w['id'])
        require(float(w['length'])>=math.dist(grid[a][:2],grid[b][:2])*2.54,'too short',w['id'])
        parent[root(a)]=root(b)
    labels=defaultdict(set);nodes=defaultdict(set)
    for p in pins:
        h=p['hole'];n=p['net'] if p['net']!='NC' else 'NC.'+owner[h]
        labels[root(h)].add(n);nodes[n].add(root(h))
    for k,ns in labels.items():require(len(ns)==1,'short',k,ns)
    for k,ns in nodes.items():require(len(ns)==1,'open',k,ns)
    for w in wires:require(labels[root(w['a'])]=={w['net']},'wrong wire',w['id'])
    recovered={(p['part'],p['function']):next(iter(labels[root(p['hole'])])).split('.')[0] for p in pins}
    for p in read('../flash/nets.csv'):
        require(recovered[p['device'],p['signal']]==p['net'],'wrong logic pin',p)
    return grid,body,owner,{h:root(h) for h in grid}
def run():
    pins,wires=read('pins.csv'),read('jumpers.csv')
    grid,body,owner,roots=audit(pins,wires)
    d=json.loads((B/'layout.json').read_text())
    for h,g in grid.items():require(tuple(d['holes'][h])==g,'mesh',h,g,d['holes'][h])
    require(len(d['wires'])==len(wires) and all(all(str(x[k])==v for k,v in w.items()) for x,w in zip(d['wires'],wires)),'wire list differs')
    require([[p['id'],p['model'],str(i),s,n,h] for p in d['parts'] for i,s,n,h in p['pins']]==[list(p.values()) for p in pins],'pin list differs')
    tests=[]
    for why,bad in [('overlap',pins[0]['hole']),('overlap',wires[1]['b']),('blocked','A.e5'),('blocked','B.e2'),('blocked','B.h59'),('open',None),('short','D.a55')]:
        broken=[dict(w) for w in wires]
        if bad is None:broken.pop(0)
        else:broken[0]['a']=bad
        if why=='short':
            broken[0]['length']=500
            broken[0]['a']=next(h for h in grid if h not in owner and h not in body and roots[h]==roots['B.T+2'])
        try:audit(pins,broken)
        except ValueError as e:
            require(e.args[0]==why,'unexpected rejection',e.args,why)
            tests.append(str(e.args))
        else:raise ValueError('accepted bad layout',why)
    with (B/'occupancy.csv').open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.writer(f);out.writerow(['hole','x_pitch','y_pitch','clip','owner','blocked_by','root'])
        for h,(x,y,k) in sorted(grid.items()):out.writerow([h,x,y,k,owner.get(h,''),body.get(h,''),roots[h]])
    stats=dict(holes=len(grid),pins=len(pins),wires=len(wires),ends=2*len(wires),occupied=len(owner),blocked=len(body),free=len(grid)-len(owner)-len(body),rejected=tests)
    print(stats)
    (B/'audit.json').write_text(json.dumps(stats,indent=2),'utf8')
if __name__=='__main__':run()
