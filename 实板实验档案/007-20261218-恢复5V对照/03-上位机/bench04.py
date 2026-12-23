"""Page 03 revision from experiment 003. No alternative USB device."""
import time,csv,sys,hashlib
from pathlib import Path
from contextlib import contextmanager
from audio import INPUT, d, frame, send
from capture import capture
from ram_check import packet
ROOT=Path(__file__).resolve().parent
OUT=ROOT.parent/'04-原始数据'
wave=bytes(int(n,16) for n in (ROOT/'1m.hex').read_text('ascii').split())
if hashlib.sha256(wave).hexdigest()!='8e723ad91e46ef1a186b2ed3c99a8bf1c571786bc7ceae2b367cbfc80857a394':raise ValueError('PROM')
@contextmanager
def board():
    import ftd2xx as ft
    ports=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    if not __debug__ or len(ports)!=1:raise RuntimeError('bridge')
    p=ports[0]
    if (p['location'],p['type'],p['id'])!=(26,8,0x04036014) or p['flags']&1:raise RuntimeError(p)
    dev=ft.open(p['index'])
    try:
        if dev.getDeviceInfo()['description']!=p['description']:raise IOError('changed')
        dev.setTimeouts(2500,2500)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        time.sleep(.05)
        dev.setLatencyTimer(2)
        dev.purge()
        try:
            assert send(dev,d(240)+INPUT+b'\xaa',2)==b'\xfa\xaa'
            assert send(dev,frame(128),2)==b'\x80\x80'
            yield dev
            assert send(dev,frame(128),2)==b'\x80\x80'
        finally:dev.write(d(240)+INPUT+b'\x87')
    finally:dev.close()
read_only=INPUT+d(240)*2+d(112)*2+d(48)*10+b'\x83'+d(48)*4+b'\x83'+d(112)*2+d(240)*2
def feedback(dev):
    path=OUT/('fb-'+str(time.time_ns()))
    with path.with_suffix('.csv').open('x',newline='') as f,capture(path.with_suffix('.wav')) as start:
        log=csv.writer(f)
        log.writerow('mode n before after phase_read phase_read2 step low next_phase sample s1 s2 next_read next_read2'.split())
        time.sleep(.25)
        for mode,step in [('8bit',47),('pause',47),('20bit',0x458ab),('20jump',0x5a987)]:
            assert send(dev,packet(0,True),2)==bytes(2)
            low=0
            expected=0
            bits=8 if step<256 else 20
            origin=time.perf_counter()
            for n in range(640):
                t=time.perf_counter()
                a,b=send(dev,read_only,2)
                # The accumulator consumes the previous SRAM read, not the oracle.
                phase=((a<<(bits-8))|low)
                if mode!='pause' or not (160<=n<416):
                    phase=(phase+step)%(1<<bits)
                    expected=(expected+step)%(1<<bits)
                high=phase>>(bits-8)
                low=phase & ((1<<(bits-8))-1)
                code=128+round((wave[high>>3]-7)/3.5)
                # Sample first. DAC holds while RAM is overwritten with phase.
                s1,s2,u,v=send(dev,frame(code)+packet(high,True),4)
                log.writerow([mode,n,t-start,time.perf_counter()-start,a,b,step,low,phase,code,s1,s2,u,v])
                if a!=b or phase!=expected or (s1,s2,u,v)!=(code,code,high,high):raise IOError((mode,n))
                while time.perf_counter()<origin+(n+1)/400:pass
            print(mode,step,'400/s',time.perf_counter()-origin,'s',flush=True)
            assert send(dev,frame(128),2)==bytes([128]*2)
            time.sleep(.22)
    print('Feedback 2560 samples OK')
def negatives(dev):
    for prev in range(256):
        bad=prev^255
        data=packet(prev,True)+packet(bad,False)+read_only
        assert send(dev,data,6)==bytes([prev])*6
    for val in (0,255,85,170):
        assert send(dev,packet(val,True),2)==bytes([val])*2
        time.sleep(.25)
        assert send(dev,read_only,2)==bytes([val])*2
    print('256 inhibited /WE complement attempts + 4 delayed reads OK')
if __name__=='__main__' and sys.argv[1:]==['--page03-26']:
    with board() as dev:
        negatives(dev)
        feedback(dev)
