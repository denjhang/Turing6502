"""014P. Send one U4 address per time slot via SRAM, never a PC audio stream."""
import argparse
import numpy as np
import saw as s

FS=168000
b=s.b
root=s.root

def table255():
    # Same D control sequence, lengths and RAM checks as 014O.
    table=np.zeros((96,256,86),'u1')
    for x in range(64,96):
        cmd=s.slot(x,255,'post')
        s.check(cmd,x,255)
        table[x,255]=np.frombuffer(cmd,'u1')
    return table

def pair(mode):
    t=np.arange(FS*2)/FS
    # Strict 4:1 allocation on five consecutive slots vs a 1:1 control.
    period=2 if mode=='equal' else 5
    freq=np.where(np.arange(len(t))%period==1,494,330)
    return (64+np.floor(32*freq*t)%32).astype('u1')

def music(start,length):
    # Reuse the actual 014N address and continuous-decay commands.
    src=next(root.parent.glob('014N-*'))/'记录'/'1797844104845131400'
    def read(name):
        data=np.fromfile(src/name,'u1',offset=start*FS,count=length*FS)
        assert len(data)==length*FS
        return data
    return read('phase.bin'),read('gain.bin')

def shape(ph,g):
    # One voice per slot. Feed forward rounding residue to the next U4 address.
    # No waveform summation. Mean of the eight saw levels is 127.5.
    idx=(ph.astype(np.int64)-64)//4
    num=7*255+(2*idx-7)*g
    ideal=np.cumsum(num)
    steps=np.diff((ideal+255)//510,prepend=0)
    assert steps.min()>=0 and steps.max()<=7
    assert abs(int(steps.sum()*510-ideal[-1]))<=255
    return (64+steps*4+(ph%4)).astype('u1')

def play(key,ph,table):
    assert ph.min()>=64 and ph.max()<96 and len(ph)%FS==0
    gain=np.full_like(ph,255)
    b.stream=s.stream
    pieces=len(ph)//FS
    for trial in range(2):
        p=b.play(key,(table,list(zip(np.split(ph,pieces),np.split(gain,pieces)))))
        t,z=np.loadtxt(p/'capture.csv',delimiter=',').T
        print(key,p.name,round(float(max(t-z)),3),flush=True)
        if max(t-z)<.14 or pieces>8:break
    return p

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--dual-26',action='store_true',required=True)
    parser.add_argument('tests',nargs='+',choices=('equal','weighted','shape'))
    a=parser.parse_args()
    lut=table255()
    for mode in a.tests:
        if mode in ('equal','weighted'):
            ph=pair(mode)
        else:
            ph={'shape':shape}[mode](*music(91,4))
        play(mode,ph,lut)

