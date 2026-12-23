from bach import env,score,h,burst
import time,csv
from capture import capture
from calibrate import readwav,level
root=score.root
def bench(tx,*args):
    snap=b''.join(h.get(i) for i in range(32))
    def init(s):
        tx(h.SAFE+b''.join(h.put(i,b) for i,b in enumerate(s)))
        assert tx(snap,32)==s
    rows=[]
    with capture(root/'envelope.wav') as pos:
        time.sleep(.50)
        try:
            for f in (440,659.255,440):
                k=round(f*h.M/h.FS)
                init(h.encode([(k,0,0,15)]+[(0,0,0,0)]*3))
                tx(h.start(True),1)
                t=time.perf_counter()
                for j,v in env(f,60):
                    if j:
                        time.sleep(max(0,t+j/60-time.perf_counter()))
                        tx(burst.begin()+burst.put(20,v)+burst.finish())
                    rows.append((f,v,pos()))
                time.sleep(.18)
                tx(h.stop(True),1)
                got=tx(snap,32)
                print('end',f,h.decode(got)[0])
        finally:
            tx(h.stop(True),1)
            init(bytes(32))
            tx(h.start(False),1)
            time.sleep(.01)
            tx(h.stop(False),1)
            assert tx(snap,32)==bytes(32)
    x=readwav(root/'envelope.wav')
    with (root/'envelope-test.csv').open('w',newline='') as out:
        a=csv.writer(out);a.writerow(['hz','wave','code','t','rms_dbfs'])
        for (f,v,t),(_,_,end) in zip(rows,rows[1:]+[(0,0,len(x)/48000)]):
            window=x[round((t+.025)*48000):round((end-.012)*48000)]
            val=round(level(window),2) if len(window)>600 else None
            a.writerow([f,v>>4,v&15,t,val]); print(f,v>>4,v&15,val)
if __name__=='__main__':
    assert not (root/'envelope.wav').exists()
    h.bench=bench
    h.main()

