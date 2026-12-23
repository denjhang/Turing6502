"""Ode to Joy, 4 independent S11A parts, 90 bpm. All durations in 60 Hz ticks."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
B=40
melody=[
'64 64 65 67','67 65 64 62','60 60 62 64','64:3 62:1 62:4',
'64 64 65 67','67 65 64 62','60 60 62 64','62:3 60:1 60:4',
'62 62 64 60','62 64:1 65:1 64 60','62 64:1 65:1 64 62','60 62 55:4',
'64 64 65 67','67 65 64 62','60 60 62 64','62:3 60:1 60:4']
# Bass, tenor, alto and upper neighbour for broken chords
chords={'C':(36,48,55,60),'G':(43,50,59,62),'F':(41,48,57,60),'A':(45,52,57,60),
        'D':(38,53,57,62),'E':(40,52,55,59),'G7':(43,53,59,62),'B':(35,50,55,59)}
changes='C G|C G|A C|C G|C F|E G|F C|G C|G A|D A|G7 E|F G|C F|C G7|A C|G7 C'.split('|')
def build():
    lanes=[[] for _ in range(4)]
    def note(i,t,n,k):
        assert not lanes[i] or lanes[i][-1][0]+lanes[i][-1][1]<=t
        lanes[i].append((t,n,k))
    # Two gentle opening bars
    for j,k in enumerate([48,55,60,64,50,55,59,62]):
        note([3,2,1,0][j%4],12+j*B,min(3,8-j)*B,k)
    start=12+8*B
    for p in range(2):
        tr=2*p
        for bar,(m,h) in enumerate(zip(melody,changes)):
            base=start+(16*p+bar)*4*B
            cursor=base
            for token in m.split():
                key,_,n=token.partition(':')
                length=int(n or 2)*B//2
                note(0,cursor,length,int(key)+tr)
                cursor+=length
            assert cursor==base+4*B
            for half,sym in enumerate(h.split()):
                t=base+half*2*B
                bass,ten,alt,top=[n+tr for n in chords[sym]]
                note(3,t,2*B,bass)
                if not p:
                    if bar>=2:note(2,t+B//2,3*B//2,ten)
                    if bar>=4:note(1,t+B,B,alt)
                else:
                    note(2,t,2*B,ten)
                    note(1,t+B//2,B,alt)
                    note(1,t+3*B//2,B//2,top)
    end=start+32*4*B
    for i,k in enumerate([69,61,55,45]):note(i,end,2*B,k)
    for i,k in enumerate([74,66,57,38]):note(i,end+2*B+i*2,4*B,k)
    return lanes

