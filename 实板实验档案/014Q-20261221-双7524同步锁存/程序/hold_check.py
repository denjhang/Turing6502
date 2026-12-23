"""Compare F with N. Keep all phase and data transactions. In N skip DAC strobes."""
import sys
import numpy as np
import saw as s
from sync import old, root
def test(key):
    b=s.b
    src=old/'记录'/'1797844368924569700'
    a,v=(np.fromfile(src/(name+'.bin'),'u1') for name in ['phase','gain'])
    assert len(a)==len(v)==336000 and np.all(v==186)
    tab=np.zeros((96,256,86),'u1')
    for x in range(64,96):
        cmd=s.slot(x,186,'post')
        s.check(cmd,x,186)
        if key=='N':
            pulse=s.D(184)+s.D(152)*2+s.D(184)
            assert cmd.count(pulse)==1
            cmd=cmd.replace(pulse,s.D(248)*4)
            assert len(cmd)==86
        tab[x,186]=np.frombuffer(cmd,np.uint8)
    def prepared(dev,p,items):
        b.sample(dev,80)
        b.gain(dev,186)
        (p/'strobe.txt').write_text('off after init' if key=='N' else 'on')
        s.stream(dev,p,items)
    b.stream=prepared
    print('PLAY',key,flush=True)
    b.play(key,(tab,list(zip(np.split(a,2),np.split(v,2)))))
if __name__=='__main__' and __debug__ and sys.argv[1:]==['--sync-26']:
    for k in ['N','Fref','N']:test(k)
