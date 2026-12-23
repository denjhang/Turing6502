"""Match DQ stimuli, move only CS#. Test FTDI drive and actual SRAM drive."""
from stream import setup
from bench04 import *
import math
FS=512
def gap(n):
    return bytes((0x8f,n-1,0))
def direct(a,b,mode):
    # RAM disabled. 100 byte clocks = 800 us; identical waits in each slot.
    def slot(value,which):
        def dwell(active):return d(0xe0 if active else 0xf0)*4
        short=mode==which
        long=mode==which+'long'
        return (bytes((0x82,value,255))+d(240)*4+b'\x83'+dwell(short or long)+gap(1)
                +dwell(long)+gap(88)+dwell(False)+gap(11)+b'\x83')
    return d(240)*2+slot(a,'A')+slot(b,'B')
def sram(a,b,mode):
    def piece(v,which):
        cmd=frame(v)
        if mode!=which:cmd=cmd.replace(d(32),d(48))
        end=d(112)*2+d(240)*2
        assert cmd.endswith(end)
        # Hold the SRAM data stable with CS# high. Read yet again at the end.
        return cmd[:-len(end)]+gap(85)+b'\x83'+end
    return piece(a,'A')+piece(b,'B')
def measure(dev,kind):
    path=OUT/(kind+'-'+str(time.time_ns()))
    def prepare(n,mode):
        a=128+round(2*math.sin(math.tau*80*n/FS))
        b=128+round(2*math.sin(math.tau*128*n/FS))
        if mode=='refA':b=a
        if mode=='refB':a=b
        if kind=='direct':
            buf=direct(a,b,mode)
            if mode.startswith('ref'):buf=buf.replace(d(240),d(224))
            count=2
        else:
            buf=sram(a,b,mode)
            count=3
        return buf,bytes([a]*count+[b]*count)
    modes=['none','A','B','Along','Blong','refA','refB'] if kind=='direct' else ['none','A','B','A','B']
    table={(n,m):prepare(n,m) for n in range(32) for m in modes}
    with path.with_suffix('.csv').open('x',newline='') as f,capture(path.with_suffix('.wav')) as start:
        log=csv.writer(f)
        log.writerow(['block','mode','n','t0','t1','A','B','reads_hex'])
        time.sleep(.30)
        for block,m in enumerate(modes):
            t=time.perf_counter()
            for n in range(FS):
                buf,want=table[n%32,m]
                now=time.perf_counter()
                got=send(dev,buf,len(want))
                end=time.perf_counter()
                log.writerow([block,m,n,now-start,end-start,want[0],want[-1],got.hex()])
                if got!=want:raise IOError((m,n,want,got))
                if end-start>9.65:raise TimeoutError('capture')
                while time.perf_counter()<t+(n+1)/FS:pass
            print(block,m,time.perf_counter()-t,flush=True)
            assert send(dev,d(240)*4+INPUT+frame(128),2)==b'\x80\x80'
            time.sleep(.19)
if __name__=='__main__' and len(sys.argv)==3 and sys.argv[1]=='--page03-26' and sys.argv[2] in ('direct','sram'):
    with board() as dev:
        setup(dev)
        measure(dev,sys.argv[2])
