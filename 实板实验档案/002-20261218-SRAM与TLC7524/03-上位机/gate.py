"""Independent page 03 DAC comparison. /CE /WE high. FT232H drives DQ."""
from pathlib import Path
import csv,time,ftd2xx as ft
from capture import capture
from audio import send,d,INPUT
def data(code):
    return bytes([0x82,code,0xff])
def frame(code,method):
    bus=data(code)+b'\x83'
    if method=='open':
        return d(0xa0)*3+bus+d(0xa0)*8+b'\x83'
    assert method in ('inhibit','pulse','wide')
    active=d(0xa0 if method!='inhibit' else 0xb0)
    return d(0xf0)*3+bus+d(0xb0)*8+active*(80 if method=='wide' else 4)+d(0xb0)*8+b'\x83'+d(0xf0)*2
def measure():
    pl=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    assert len(pl)==1 and pl[0]['type']==8 and pl[0]['id']==0x04036014 and pl[0]['location']==26 and not pl[0]['flags']&1
    dev=ft.open(pl[0]['index'])
    base=Path(__file__).resolve().parents[1]/'04-原始数据'/('gate-'+str(time.time_ns()))
    try:
        assert dev.getDeviceInfo()['description']==pl[0]['description']
        dev.setTimeouts(800,800)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        time.sleep(.05)
        dev.setLatencyTimer(2)
        dev.purge()
        try:
            assert send(dev,d(240)+INPUT+b'\xaa',2)==b'\xfa\xaa'
            with base.with_suffix('.csv').open('x',encoding='ascii',newline='') as f,capture(base.with_suffix('.wav')) as start:
                log=csv.writer(f)
                log.writerow(['phase','s_before','s_after','code','C_before','C_after'])
                def put(label,v,how):
                    buf=frame(v,how)
                    t=time.perf_counter()
                    a,b=send(dev,buf,2)
                    log.writerow((label,t-start,time.perf_counter()-start,v,a,b))
                    if (a,b)!=(v,v):raise IOError((label,v,a,b))
                put('init',128,'pulse')
                time.sleep(.45)
                for how in ('inhibit','pulse','wide','open'):
                    put('start',128,how)
                    deadline=time.perf_counter()
                    for k in range(960):
                        put(how,136 if k%2==0 else 120,how)
                        deadline+=.00125
                        if time.perf_counter()>deadline:deadline=time.perf_counter()
                        while time.perf_counter()<deadline:pass
                    put('hold',128,how)
                    if how=='open':assert send(dev,d(0xb0)*8+d(0xf0)*8+b'\x81',1)[0]&240==240
                    time.sleep(.35)
        finally:
            dev.write(d(0xf0)+INPUT+b'\x87')
    finally:
        dev.close()
if __name__=='__main__':
    import sys
    if __debug__ and sys.argv[1:]==['--page03-26']:measure()
