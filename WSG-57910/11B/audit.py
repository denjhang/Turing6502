"""Reproduce S11A stop and sensitivity for S11B. Zero USB, no audio."""
from build import B,A,old,pins
import csv,itertools,statistics,hashlib
def audit():
    def load(u):
        p=A/f'ROM/U{u}_S11A_SST39SF040.bin'
        raw=p.read_bytes()
        assert hashlib.sha256(raw).hexdigest()+'  '+p.name in (p.parent/'SHA256SUMS.txt').read_text()
        return raw
    m,e=load(10),load(13)
    def tick(q,x,d):
        return (m[q|((d&63)<<8)|((x&3)<<14)|((x&112)<<12)],
                e[((x&12)<<6)|((q&128)<<3)|((x&3)<<11)|((x&112)<<9)|((q&16)<<12)|((d&96)<<12)])
    # Silent all-zero memory. Stop after each possible run offset.
    q,x=40,16
    l=[]
    for i in range(168):
        u,v=q,x
        samples=[]
        for j in range(200):
            before=u
            u,v=tick(u,v,8)
            if not before&4 and u&4:samples.append(u&3)
            if (u,v)==(40,0):break
        assert j<199 and (not samples or samples[-1]==3)
        l.append(j+1)
        for d in [8,9]*20:
            u,v=tick(u,v,d)
            assert not u&4 and v==0 and u&32
        q,x=tick(q,x,24)
    assert (q,x)==(40,16)
    print('S11A stop request to T0 min/max ticks',min(l),max(l))
    d=B.parent/'board/20261223-030206-S11A-WriteAB/digital.csv'
    rows=list(csv.DictReader(d.read_text().splitlines()))
    def median(k,col):
        return statistics.median(float(r[col]) for r in rows if r['kind']==k)
    for k in ['hold','same','long','dwell']:
        us=((median(k,'time')-median('clock','time'))*1000-42*(median(k,'p1')-median('clock','p1')))/12
        print(k,round(us,2),'us inactive per action; estimated')
    print('net name changes',sum(v!=old[k] for k,v in pins.items()))
    # Scenario values from ../timing.py, not part guarantees. U2 access
    # conservatively charged from OE#; U3 already holds P. Unit ns.
    with (B/'sensitivity.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['path','flash_ns','line_pF','cq_ns','contam_ns','hold_ns','skew_ns','slack_ns'])
        for rom,pf in itertools.product([70,90,150],[10,50,100]):
            line=5+2.2*50*pf/1000
            for name,parts,n in [('feedback',[rom],1),('U2-U3',[100],1),('U2-U4-U5',[100,rom],1),
                ('U6-to-WE-fall',[rom],1),('U3-U4-U13-U12',[rom,rom],4)]:
                slack=n*250-30-sum(parts)-(len(parts)+1)*line-20-10
                w.writerow([name,rom,pf,30,'','',10,round(slack,2)])
                if name=='U2-U4-U5' and rom==70:print(name,pf,'pF',round(slack,2),'ns')
            # A0..A4 are already stable for one tick before OE# falls.
            # Critical setup uses the later of the two valid-data deadlines.
            for oe in (35,50,70,100):
                slack=250-30-max(100-250,oe)-rom-3*line-20-10
                w.writerow([f'U2 tAA100 tOE{oe} to U4-U5',rom,pf,30,'','',10,round(slack,2)])
                if rom==70 and pf==50:print('U2 tOE',oe,'ns, U4 70 ns 50 pF',round(slack,2),'ns')
        for name,paths in [('WE#-U12', [0]),('U9-U10-U9',[0,5,10]),('U12-U13-U12',[0,5,10])]:
            for cq,contam,hold,skew in itertools.product([3,8,15],paths,[0,5],[0,3,10]):
                w.writerow([name,'','',cq,contam,hold,skew,cq+contam-hold-skew])
if __name__=='__main__':audit()
