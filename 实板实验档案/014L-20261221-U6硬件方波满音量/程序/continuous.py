import tone,dual as b,step as w,sys,time,json,os
from pathlib import Path
stop=b.ROOT/'stop-tone.flag'
def stream(dev,p,rows):
    b.sample(dev,0)
    buf=tone.frame(2,16)*1024
    expect=bytes(range(128,160,2))*64
    for gain in range(0,225,4):b.gain(dev,gain)
    b.sample(dev,128)
    t=time.perf_counter();i=0
    print('TONE',p,flush=True)
    while not stop.exists():
        data=w.send(dev,buf,1024)
        if data!=expect:raise IOError('U6 phase mismatch')
        i+=1
        if i==1 or i%16==0:
            d=dict(pid=os.getpid(),batch=p.name,blocks=i,frames=i*1024,meanHz=round(i*64/(time.perf_counter()-t),2),gain=224,step=2,timestamp=time.time())
            (p/'tone.json').write_text(json.dumps(d))
            if i==1:print(d,flush=True)
    for gain in range(224,-1,-4):b.gain(dev,gain)
if __name__=='__main__' and sys.argv[1:]==['--dual-26']:
    b.stream=stream
    print(b.play('U6-continuous-square',None))
