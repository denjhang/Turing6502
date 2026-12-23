"""014F buffered midpoint only. Replay the 014E controls and retune for actual weak notes."""
import argparse, dwell, probe, levels
from probe import c
def plan(mode):
    if mode=='pilot':return [('post-pilot',[329.627557]*3,[182]*3,23500,57300)]
    if mode in ('fall24','rise24'):return levels.plan(mode)
    if mode in ('soft','softrev'):return dwell.plan(mode)
    if mode in ('isolate','swap'):return probe.plan(mode)
    if mode in ('song','even'):return c.plan(mode)
    if mode in ('small','smallrev'):
        rows=dwell.plan('softrev' if mode=='smallrev' else 'soft')
        return [(name,notes,[42]*3 if g[1]==182 else [42,36,46],n,hz) for name,notes,g,n,hz in rows]
    if mode in ('match','reverse','louder'):
        v,other=(96,[96,58,118]) if mode=='louder' else (42,[42,20,56])
        rows=dwell.plan('softrev' if mode=='reverse' else 'soft')
        return [(name,notes,[v]*3 if g[1]==182 else other,n,hz) for name,notes,g,n,hz in rows]
    if mode=='balanced':
        return [(name.replace('post-shared','dwell-balanced'),ns,g,n,hz) for name,ns,g,n,hz in plan('shared')]
    if mode in ('curved','shared'):
        peaks=[96,48,124] if mode=='curved' else [96]*3
        return [(name.replace('song',mode),notes,peaks,n,hz) for name,notes,g,n,hz in c.plan('song')]
    raise ValueError(mode)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['balanced','small','smallrev','match','reverse','louder','curved','shared','pilot'])
    ap.add_argument('--dual-26',action='store_true',required=True)
    mode=ap.parse_args().mode
    c.build=dwell.build
    c.b.stream=c.stream
    c.review(c.b.play(mode,plan(mode)))
