"""013A. Use only with the 013 Step 040 board. Reuse unchanged driver and interlocks."""
import argparse,json
from trio import ROOT, SINE, CHORDS, play, audio, np, sequence
RATE=208125
GAIN=[.82,.63,.75]
ADDR=np.array([np.flatnonzero(SINE==i)[0] for i in range(124,132)],np.uint8)

def render(mode,j=0,steady=False):
    freq=[440*2**((m-69)/12) for m in CHORDS[j][1]]
    length=1.32 if not steady else .78
    t=np.arange(round(length*RATE/3))*3/RATE
    gains=GAIN if not steady else [.72,.36 if j==1 else .72,.72]
    if steady:freq=[440*2**((m-69)/12) for m in CHORDS[0][1]]
    parts=[]
    for k,(f,g) in enumerate(zip(freq,gains)):
        age=np.maximum(t-(0 if steady else .009*k),0)
        if steady:
            env=np.minimum(1,age/.012)*np.clip((length-t)/.012,0,1)
        else:
            env=np.minimum(1,age/.004)*(.64*np.exp(-age/.14)+.36*np.exp(-age/.57))*np.clip((length-t)/.16,0,1)
        parts.append(3*g*env*np.sin(2*np.pi*f*age))
    v=np.stack(parts,axis=1)
    if mode=='mix2':v=np.repeat(v.mean(axis=1),3)
    v=v.ravel()
    # One cumulative error state for all three slots, quantization only at output.
    if mode in ('upper','clean'):
        # Softly move the quiescent code away from the 127/128 carry crossing.
        # Keep 3-way time slots, limit the feedback state during overload.
        u=np.arange(len(v))/RATE
        mid=128+1.5*np.clip((u-.08)/.26,0,1)*np.clip((length-u)/.10,0,1)
        out=[]
        e1=e2=0.
        for i,value in enumerate((v+mid).tolist()):
            a=value+1.7*e1-.7*e2
            floor=128 if 128.8 < value < 131 else 124
            if mode=='clean' and i>=int(.34*RATE):floor=128
            q=max(floor,min(131,round(a)))
            e2,e1=e1,max(-1.,min(1.,a-q))
            out.append(q)
        code=np.array(out)
    elif mode=='shared1':
        code=128+np.diff(np.rint(np.cumsum(v)),prepend=0)
    elif mode in ('shared2','mix2'):
        # Offset by half a code to retain symmetric +/-2.5 input headroom.
        code=128+np.diff(np.rint(np.cumsum(np.cumsum(v-.5))),n=2,prepend=[0.,0.])
    else: raise ValueError(mode)
    if code.min()<124 or code.max()>131:raise ValueError((code.min(),code.max()))
    addr=ADDR[code.astype(int)-124]
    if not np.array_equal(SINE[addr],code):raise ValueError('address')
    return (mode+'-'+str(j),addr.tobytes()+bytes(3),freq,gains)

def rows(target):
    if target.startswith('solo-'):return [render(target[5:])]
    if target=='compare':return [render(mode) for mode in ('shared1','shared2','mix2')]
    if target=='levels':return [render('shared2',i,True) for i in range(3)]
    return [render(target,i) for i in range(5)]

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('target',choices=['compare','shared2','shared1','mix2','levels','solo-shared1','solo-shared2','solo-mix2','upper','solo-upper','clean'])
    ap.add_argument('--step-26',action='store_true')
    opt=ap.parse_args()
    blocks=rows(opt.target)
    if opt.step_26:
        p=play(blocks)
        (p/'mode.txt').write_text(opt.target)
        audio(p)
    else:print([(label,len(a)) for label,a,*_ in blocks])
