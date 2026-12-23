import dual as b,tone,step as w, time,json,sys
def run(dev,p,unused):
    b.sample(dev,0x80)
    info=[]
    with b.capture(p/'capture.wav') as start:
        time.sleep(.30)
        old=0
        for j,(gain,s) in enumerate([(0,2),(255,2),(255,3),(255,4),(0,2),(255,2),(255,3),(255,4),(0,2)]):
            if gain!=old:
                # Shift to the nearest wave center, ramp the hardware attenuator,
                # then restore the fixed bank address before clocking U6.
                b.sample(dev,0)
                for g in range(old,gain,1 if gain>old else -1):
                    b.gain(dev,g)
                    time.sleep(.0005)
                b.gain(dev,gain)
                b.sample(dev,128)
                old=gain
            n=8192
            t=time.perf_counter()
            data=w.send(dev,tone.frame(s,16)*n,n)
            end=time.perf_counter()
            (p/f'{j}.bin').write_bytes(data)
            assert data==bytes(128+((i*s)&31) for i in range(n))
            row=dict(label=f'U7={gain} step={s}',gain=gain,step=s,n=n,t=t-start,u=end-start,hz=n*s/32/(end-t))
            info.append(row)
            print(row,flush=True)
            (p/'log.json').write_text(json.dumps(info,indent=1))
        b.gain(dev,0)
        time.sleep(.35)
    assert w.run(dev,[],lambda r:None)==128
if __name__=='__main__' and sys.argv[1:]==['--dual-26']:
    b.stream=run
    print(b.play('U6-hardware-square-ramp',None))

