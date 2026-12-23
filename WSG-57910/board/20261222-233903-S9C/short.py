"""Run once with --s9c-location 26. Real board, no audio playback device."""
import csv
import time
from pathlib import Path
from capture import capture
import host, sys
wave_id=int(sys.argv.pop(1))
assert wave_id in (0,2)

here = Path(__file__).resolve().parent
job = str(time.time_ns())


def measure(tx, audio):
    read = b''.join(host.get(i) for i in range(8))
    def init(b):
        tx(b''.join(host.put(i,b[i]) for i in (4,5,6,7,0,1,2,3)))
        actual = tx(read,8)
        if actual != b:
            raise IOError(('init', b.hex(), actual.hex()))
    with (here/(job+'-test.csv')).open('x',newline='') as fp:
        w=csv.writer(fp)
        w.writerow(['test','wb','wait','start','end','before','actual','mod32'])
        def trial(name,b,wb,secs,origin):
            tx(host.start(wb)+b'\x81',1)
            t=time.perf_counter()
            try:
                time.sleep(secs)
            finally:
                end=time.perf_counter()
                tx(host.stop(wb)+b'\x81',1)
            r=tx(read,8)
            n=(r[1]-b[1])%32
            w.writerow([name,int(wb),secs,round(t-origin,6),round(end-origin,6),b.hex(),r.hex(),n])
            fp.flush()
            host.check(b,r,wb)
            return r
        origin=time.perf_counter()
        b=bytes.fromhex('83a2c1ff00000000')
        init(b)
        for i in range(2):
            b=trial('test'+str(i),b,i%8!=0,.005+i*.00037,origin)
        b=trial('hold',b,False,.25,origin)
        b=trial('long',b,True,.02,origin)
        print('4 checks passed',job)
        if not audio:
            return
        quiet=bytes(8)
        try:
            with capture(here/(job+'.wav')) as origin:
                for name,levels in [('quiet',[0]*4),('ch1',[0,1,0,0]),('ch2',[0,0,1,0]),
                                    ('ch3',[0,0,0,1]),('ch0',[1,0,0,0]),('all',[1]*4)]:
                    b=bytes([32*wave_id]*4+levels)
                    init(b)
                    r=trial(name,b,True,.18,origin)
                    print(name,r.hex())
                    init(quiet)
                    trial('mute',quiet,False,.025,origin)
                time.sleep(.12)
        finally:
            init(quiet)
            trial('end',quiet,False,.01,time.perf_counter())
            print('mute, RAM zero')


if __name__=='__main__':
    host.bench=measure
    host.main()
