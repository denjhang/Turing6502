"""Prebuffered trial, same GPIO commands as stream.py, per-frame RAM reads."""
from music import *
def take(dev,tag,values,blocks,delay=14):
    frames={v:frame(v)+bytes((143,delay-1,0)) for v in range(126,131)}
    data=b''.join(frames[v] for v in values)+b'\x87'
    path=OUT/(tag+'-'+str(time.time_ns()))
    with capture(path.with_suffix('.wav')) as start:
        time.sleep(.20)
        t=time.perf_counter()
        n=dev.write(data)
        sent=time.perf_counter()
        got=dev.read(len(values)*2)
        end=time.perf_counter()
        path.with_suffix('.bin').write_bytes(got)
        path.with_suffix('.input').write_bytes(values)
        stats=dict(start=t-start,write=sent-t,total=end-t,bytes_sent=n,samples=len(values),reads=len(got),blocks=blocks)
        path.with_suffix('.json').write_text(json.dumps(stats))
        print(stats)
        if n!=len(data) or got[::2]!=values or got[1::2]!=values:raise IOError('readback')
        assert send(dev,frame(128),2)==b'\x80\x80'
        time.sleep(.25)
def series(kind):
    if kind=='levels16':return [(f'vol{k}',render(f'vol{k}',2048,8204)) for k in range(16)]
    if kind=='steady':return [('steady',render('solo0',40960,8204))]
    if kind=='stairs':
        # test isolated pairs; major carry 127->128, controls either side
        return [(f'{lo}_{hi}',bytes(lo if i%32<16 else hi for i in range(4096)))
                for lo,hi in [(128,128),(126,127),(127,128),(128,129),(129,130),(127,129),(126,130),(127,128)]]
    if kind=='compare':
        return [(t,render(t,6144,8204)) for t in ['vol15','vol10','vol5','vol10','vol15','vol0']]
    if kind=='triad':
        return [(t,render(t,8192,8204)) for t in ('solo0','solo1','solo2','mix','tdm')]
    if kind=='prom':
        return [(f'wave{k}',render(f'wave{k}',4096,8204)) for k in range(8)]
    raise ValueError(kind)
if __name__=='__main__' and sys.argv[1:2]==['--page03-26']:
    tag=sys.argv[2]
    seq=series(tag)
    with board() as dev:
        dev.setTimeouts(7500,7500)
        setup(dev)
        take(dev,tag,b''.join(s for t,s in seq),[(t,len(s)) for t,s in seq])
