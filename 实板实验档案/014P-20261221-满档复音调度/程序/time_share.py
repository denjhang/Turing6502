"""Full hardware volume, variable voice time. No DAC samples are mixed on the PC."""
import numpy as np
import full as f
import sys
fs=f.FS

def schedule(start,length):
    # Compute the same envelopes and phase velocities as 014N.
    size=length*fs
    gains=np.zeros((4,size),np.float32)
    phases=np.full((4,size),80,'u1')
    for lane,notes in enumerate(f.s.assign()):
        for a,e,key,vel,z in notes:
            left=max(round((a-start)*fs),0)
            right=min(round((z-start)*fs),size)
            if left>=right:continue
            t=np.maximum(0,np.arange(left,right)/fs+start-a)
            freq=440*2**((key-69)/12)
            phases[lane,left:right]=64+((np.rint(t*freq*32).astype(int)+16)%32)
            tau=np.clip(.52*(261.63/freq)**.3*(vel/65)**.18,.31,.73)
            u=np.maximum(0,t-.002)
            env=np.sin(np.minimum(1,t/.002)*np.pi/2)**2
            env*=.48*np.exp(-u/.087)+.52*np.exp(-u/tau)
            env*=np.exp(-np.maximum(0,t+a-e)/.035)*np.clip((z-a-t)/.012,0,1)
            gains[lane,left:right]=env
    return phases,gains

def route(ph,g,limit,owner=None):
    # Allocate each note its own share. Reserve a center slot when the sum
    # drops below limit. Track the fractional error along each fork.
    n=g.shape[1]
    target=np.maximum(limit,g.sum(0,dtype=float))
    def fork(mask,left,total):
        p=np.divide(left[mask],total[mask],out=np.zeros(mask.sum()),where=total[mask]>0)
        selected=np.zeros(n,bool)
        selected[mask]=np.diff(np.floor(.5+np.cumsum(p)),prepend=0)>0
        return selected,mask&~selected
    music,rest=fork(np.ones(n,bool),g.sum(0,dtype=float),target)
    lo,hi=fork(music,g[0]+g[1],g.sum(0,dtype=float))
    a,b=fork(lo,g[0],g[0]+g[1])
    c,d=fork(hi,g[2],g[2]+g[3])
    out=np.empty(n,'u1')
    for i,k in enumerate([a,b,c,d]):out[k]=ph[i,k]
    out[rest]=76+4*(np.arange(rest.sum())%2)
    if owner is not None:
        owner.fill(255)
        for i,k in enumerate((a,b,c,d)):
            owner[k]=i
            assert np.array_equal(out[k],ph[i,k])
        assert np.array_equal(owner==255,rest)
    return out

def run():
    import argparse
    from pathlib import Path
    parser=argparse.ArgumentParser(description="One unmodified U4 wave address per slot, volume DAC=255.")
    parser.add_argument('--dual-26',action='store_true',required=True)
    parser.add_argument('tests',nargs='+',choices=('time','duet','bach','complete'))
    args=parser.parse_args()
    lut=f.table255()
    for key in args.tests:
        start,length,lim={'time':(91,4,1.),'duet':(91,4,2.),'bach':(85,16,1.),'complete':(0,118,1.)}[key]
        owner=np.empty(length*fs,'u1')
        output=route(*schedule(start,length),lim,owner)
        p=f.play(key,output,lut)
        owner.tofile(p/'voice.bin')

if __name__=='__main__':run()
