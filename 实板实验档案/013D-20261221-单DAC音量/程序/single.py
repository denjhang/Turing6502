"""013D: unmodified Phase Step board only. U6 disabled during playback."""
import argparse
import numpy as np
import trio as w

RATE=208265.625
wave=np.rint(7*np.sin(np.arange(32)*(np.pi/16))).astype(np.int64)
inverse=np.array([np.flatnonzero(w.SINE==v)[0] for v in range(124,132)],np.uint8)

def encode(a):
    if a.min()<124 or a.max()>131: raise ValueError('outside U4 range')
    return inverse[a-124].tobytes()+b'\x00'

def quant(product):
    # signed integer accumulator avoids drifting across periodic boundaries
    return np.diff((np.cumsum(product)+17)//35,prepend=0)

def solo(method,v,center=128):
    k=np.arange(480*160)
    y=wave[k//15%32]
    product=y*v
    if method=='round': z=(product+17)//35
    elif method=='carry': z=quant(product)
    elif method=='gate': z=((y*3+3)//7)*(k%15<v)
    else: raise ValueError(method)
    return (method+str(center)+'_'+str(v),encode(center+z),[RATE/480],[v])

def chord(v,center):
    notes=[440*2**((n-69)/12) for n in [60,64,67]]
    gains=[4,v,4]
    t=np.arange(round(.70*RATE/3))*3/RATE
    idx=np.floor(32*t[:,None]*notes).astype(int)%32
    z=quant((wave[idx]*gains).ravel())
    return ('chord'+str(center)+'_'+str(v),encode(center+z),notes,gains)

def rows(test):
    quiet=('silent',encode(np.full(76800,128)),[],[])
    if test=='decay':
        notes=[440*2**((n-69)/12) for n in [60,64,67]]
        t=np.arange(round(1.75*RATE/3))*3/RATE
        idx=np.floor(32*t[:,None]*notes).astype(int)%32
        gain=np.rint(np.minimum(1,t/.012)*np.exp(-t/.6)*15).astype(int)
        numer=(wave[idx]*gain[:,None]).ravel()+105
        offset=np.diff((np.cumsum(numer)+35)//70,prepend=0)
        return [quiet]+[(f'fade{lo}',encode(lo+offset),notes,[15,15,15]) for lo in [126,124,128,126]]
    if test=='alias':
        z=np.arange(256*310)//128%2
        pairs=[(17,16),(31,15),(17,0),(31,0),(0,1),(0,15),(17,31),(0,2),(1,3),(15,13),(16,2),(18,17),(30,31),(17,16)]
        return [('constant128',bytes(len(z)+1),[RATE/256],[])]+[
            (f'addr{a}-{b}_{w.SINE[a]}-{w.SINE[b]}',np.array([a,b],np.uint8)[z].tobytes()+bytes(1),[RATE/256],[]) for a,b in pairs]
    if test=='steps':
        z=np.arange(256*310)//128%2
        return [quiet]+[('pair'+str(c),encode(c+z),[RATE/256],[]) for c in [*range(124,131),*range(130,123,-1)]]
    if test=='solo':
        return [quiet]+[solo(m,v) for m in ['round','carry','gate'] for v in [15,8,4,2,1]]
    if test=='bias':
        return [quiet]+[solo('carry',v,c) for v in [4,2,1] for c in [128,130,130,128]]
    if test=='chord':
        return [quiet]+[chord(v,c) for c in [128,130] for v in [4,2,1,0,4]]
    raise ValueError(test)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('test',choices=['solo','bias','chord','steps','alias','decay'])
    parser.add_argument('--step-26',action='store_true',required=True)
    args=parser.parse_args()
    p=w.play(rows(args.test))
    w.audio(p)

