from capture import capture
import timed as t,host as h,engine,time,sys
from pathlib import Path
name=sys.argv.pop(1)
root=Path(__file__).resolve().parents[1]
def test(tx,*args):
    t.check_rom()
    t.reset(tx)
    wave=2
    k=round(440*h.M/h.FS)
    with capture(root/(name+'.wav')) as pos:
        try:
            time.sleep(.3)
            for lane in [0,3]:
                b=h.encode([(k,0,wave,3 if i==lane else 0) for i in range(4)])
                tx(b''.join(h.put(i,v) for i,v in enumerate(b)))
                assert tx(t.snap,32)==b
                tx(t.setup+t.finish()+b'\x81',1)
                for tag,cmd in [('run',t.wait(14934)),('rewrite', (t.wait(372)+t.begin()+t.put(20+lane,35)+t.finish())*40),('hold',t.wait(14934))]:
                    a=pos()
                    tx(cmd+b'\x81',1)
                    print(lane,tag,a,pos(),flush=True)
                tx(h.stop(True),1)
                print(h.decode(tx(t.snap,32)))
                t.reset(tx)
        finally:t.reset(tx)
if __name__=='__main__':
    assert not (root/(name+'.wav')).exists()
    h.bench=test
    h.main()
