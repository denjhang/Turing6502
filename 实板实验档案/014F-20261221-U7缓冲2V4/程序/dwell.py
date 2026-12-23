"""014E: only set U7 on master level changes, trade dwell among voices."""
import argparse
import numpy as np
import probe
from probe import c
def plan(mode):
    if mode in ('soft','softrev'):
        same=[182]*3
        contrast=[182,176,186]
        dc=[0]*3
        A=[('hold-dc-tail',dc,contrast),('post-dc-tail',dc,contrast),('post-dc-repeat',dc,same)]
        B=[('hold-tail',c.C4,contrast),('post-tail',c.C4,contrast),('post-flat',c.C4,same)]
        order=A+B if mode=='soft' else B+A
        return [(name,ns,g,31000,57300) for name,ns,g in order]
    if mode in ('time','lowtime'):
        g=[201 if mode=='time' else 182]*3
        return [('dwell-'+name,c.C4,g,31500,57300) for name in ['equal','softE','softG','softC','equal']]
    if mode in ('piano','chords'):
        return [('dwell-'+mode+'-'+name.split('-')[-1],ns,[201]*3,n,hz)
                  for name,ns,g,n,hz in c.plan('even')]
    raise ValueError(mode)
def layout(name):
    key=name.split('-')[1]
    return {'equal':[28,28,28],'softE':[32,20,32],'softG':[32,32,20],
            'softC':[20,32,32],'balanced':[28,20,36],'piano':[28,20,36],'chords':[28,20,36]}[key]
def arrays(row):
    name,ns,g,n,hz=row
    if name.startswith('dwell-balanced'):
        return c.make(('post-shared-C',ns,g,n,hz))
    if name.startswith('dwell-piano'):
        a,v=c.make(('post-even-C',ns,g,n,hz))
        # The longest slot carries the update at the end of a triplet.
        v[0:3]=174
        return a,v
    return c.make(row)
def build(row):
    name,ns,g,n,hz=row
    if not name.startswith('dwell-'):return probe.build(row)
    a,v=arrays(row)
    times=layout(name)
    assert sum(times)==84 and min(times)>=19
    if np.any(v!=v[0]):assert times[-1]>=28
    assert np.all(v.reshape(-1,3)==v[::3,None])
    table=[]
    # Drop the final 10 three-byte commands of 014D post, after SRAM is released.
    for x in range(32):
        cmd=c.slot(x,201,'post')
        c.check(cmd,x,201)
        cut=cmd[:56]
        assert cut.endswith(c.D(248)) and cmd[56:59]==c.C(201)
        table.append(cut)
    base=np.frombuffer(b''.join(table),np.uint8).reshape(32,56)
    frames=np.empty((n,258),np.uint8)
    off=0
    for i,t in enumerate(times):
        size=t*3+2
        frames[:,off:off+56]=base[a[i::3]]
        frames[:,off+56:off+size]=np.frombuffer(c.D(232)*(t-18),np.uint8)
        if i==2:
            for j in np.flatnonzero(np.diff(v[::3])!=0)+1:
                level=int(v[3*j])
                cmd=c.slot(0,level,'post')
                c.check(cmd,0,level)
                frames[j,off+56:off+86]=np.frombuffer(cmd[56:],np.uint8)
        off+=size
    assert off==258
    return frames.tobytes(),a,v
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['soft','softrev','time','lowtime','piano','chords'])
    ap.add_argument('--dual-26',action='store_true',required=True)
    mode=ap.parse_args().mode
    c.build=build
    c.b.stream=c.stream
    c.review(c.b.play(mode,plan(mode)))
