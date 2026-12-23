from stream import *
import json
def take(dev,periods,delay,n):
    path=OUT/('sweep-'+str(time.time_ns()))
    blocks=[]
    with capture(path.with_suffix('.wav')) as origin:
        time.sleep(.22)
        for i,k in enumerate(periods):
            # Keep the code span, duty and transfer length constant across pitch.
            s=bytes(126 if j%k<k//2 else 130 for j in range(n)) if k else bytes([128])*n
            t,ts,raw=stream(dev,s,delay)
            blocks.append(dict(period=k,start=t-origin,end=t+ts[-1]-origin,ends=ts))
            path.with_suffix('.'+str(i)+'.bin').write_bytes(raw)
            if send(dev,frame(128),2)!=b'\x80\x80':raise IOError('midpoint')
            time.sleep(.075)
        duration=time.perf_counter()-origin
    path.with_suffix('.json').write_text(json.dumps(dict(delay=delay,n=n,blocks=blocks,duration=duration)))
    print(periods,'host time',duration,'s',flush=True)
if __name__=='__main__' and sys.argv[1:]==['--page03-26']:
    with board() as dev:
        setup(dev)
        for a in [[0,256,164,104,66,40,32,16,8],[8,6,4,16,32,66,104,164,256]]:
            take(dev,a,14,3072)
        for a in [[0,30,16,10,8,6,4,2,30],[30,2,4,6,8,10,16,30]]:
            take(dev,a,7,4608)
