"""Same code limits. Compare 16 volume steps with quantization-error feedback."""
from stream import *
import json
def block(vol,method,n=4352,fs=15255):
    out=bytearray()
    e=0
    for i in range(n):
        v=2*vol/15*math.sin(math.tau*261.63*i/fs)
        if method=='plain':q=round(v)
        else:
            q=2*round((v+e)/2)
            e+=v-q
        assert -2<=q<=2
        out.append(128+q)
    return bytes(out)
def record(dev,method,reverse):
    p=OUT/(method+'-'+str(time.time_ns()))
    log=[]
    with capture(p.with_suffix('.wav')) as t:
        time.sleep(.17)
        for k in range(16):
            v=15-k if reverse else k
            s=block(v,method)
            t0,stamp,data=stream(dev,s,delay=7)
            log.append(dict(v=v,start=t0-t,end=t0-t+stamp[-1],chunks=stamp))
            p.with_suffix('.'+str(v)+'.bin').write_bytes(data)
        assert send(dev,frame(128),2)==b'\x80\x80'
        time.sleep(.16)
    p.with_suffix('.json').write_text(json.dumps(log))
if __name__=='__main__' and sys.argv[1:]==['--page03-26']:
    with board() as dev:
        setup(dev)
        for method,rev in [('plain',False),('spread',False),('spread',True),('plain',True)]:
            record(dev,method,rev)
