from stream import *
from analyze import load,band
def test(dev):
    path=OUT/('pair-'+str(time.time_ns()))
    choices=[(126,127),(128,129),(127,128),(129,130)]
    with path.with_suffix('.csv').open('x',newline='') as f,capture(path.with_suffix('.wav')) as start:
        log=csv.writer(f)
        log.writerow(['mode','low','high','t0','t1','data'])
        time.sleep(.2)
        for m,mode in enumerate(['RAM','FT','FT','RAM']):
            for a,b in (choices if m%2==0 else choices[::-1]):
                data=bytes([a,b])*48
                def buf(v):
                    if mode=='RAM':
                        return frame(v)+bytes((143,240,0))
                    return (d(240)*2+bytes([130,v,255])+d(240)*8+b'\x83'+d(224)*4
                            +d(240)*4+b'\x83'+bytes((143,243,0)))
                cmd=b''.join(map(buf,data))
                t=time.perf_counter()
                r=send(dev,cmd,len(data)*2)
                log.writerow([mode,a,b,t-start,time.perf_counter()-start,r.hex()])
                assert r[::2]==r[1::2]==data
                assert send(dev,d(240)*4+INPUT+frame(128),2)==b'\x80\x80'
                time.sleep(.07)
        time.sleep(.2)
if __name__=='__main__':
    if sys.argv[1:]==['--page03-26']:
        with board() as dev:
            setup(dev)
            test(dev)
    for p in OUT.glob('pair-*.wav'):
        x,rows=load(p)
        for item in rows:
            t,u=float(item['t0']),float(item['t1'])
            assert u<=len(x)/48000
            v=bytes.fromhex(item['data'])
            assert v[::2]==v[1::2]==bytes([int(item['low']),int(item['high'])])*48
            print(item['mode'],item['low'],item['high'],round((u-t)*1000,2),band(x,t,u,[256],.035)[0])
