"""014E controlled playback, same physical board as 014D."""
import argparse
import numpy as np
import chord as c
basic=c.build
def plan(mode):
    same=[201]*3
    switch=[201,192,211]
    tri=c.C4
    solo=[tri[1]]*3
    dc=[0]*3
    if mode in ('ab','ba'):
        order=[('hold-solo',solo,same),('hold-trio',tri,same),('post-repeat',tri,same),
               ('post-switch',tri,switch),('post-dc-switch',dc,switch),('post-dc-fixed',dc,same)]
        if mode=='ba':order=order[::-1]
    elif mode=='env':
        order=[('post-even-dc',dc,same),('post-song-dc',dc,switch),
               ('post-even-C',tri,same),('post-song-C',tri,switch),('post-repeat',tri,same)]
    elif mode in ('isolate','swap'):
        order=[('hold-dc-bus',dc,switch),('post-dc-bus',dc,switch),
               ('post-dc-same',dc,same),('hold-trio-bus',tri,switch),
               ('post-trio-bus',tri,switch),('post-trio-same',tri,same)]
        if mode=='swap':order=[order[i] for i in (4,5,3,1,2,0)]
    else:raise ValueError(mode)
    if mode in ('isolate','swap'):return [(label,ns,g,31200,57300) for label,ns,g in order]
    return [(label,ns,g,44600,57300) for label,ns,g in order]
def build(row):
    name,ns,g,n,hz=row
    if not name.startswith('hold-'):return basic(row)
    cmd,a,v=basic(('post-hold',ns,g,n,hz))
    assert v[0] in (182,201,42,96)
    # Preserve DQ and CS# traffic and length. Suppress only U7 WR#.
    t=np.frombuffer(cmd,np.uint8).reshape(len(a),-1).copy()
    pulse=c.D(152)*2
    off=c.slot(0,201,'post').index(pulse)
    assert (t[:,off:off+6]==np.frombuffer(pulse,np.uint8)).all()
    t[:,off+1]=t[:,off+4]=184
    return t.tobytes(),a,v
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['ab','ba','env','isolate','swap'])
    ap.add_argument('--dual-26',action='store_true',required=True)
    m=ap.parse_args().mode
    c.build=build
    c.b.stream=c.stream
    c.review(c.b.play(m,plan(m)))
