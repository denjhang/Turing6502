"""Test host -> SRAM write commands with OE#/DAC CS# high throughout.
The GPIO reads here only observe the FT232H drive, not the RAM contents."""
import time, sys, csv
from pathlib import Path
from datetime import datetime
from audio import send,d,IDLE,INPUT,frame
def write_frame(code):
    packet=frame(code).split(INPUT,1)[0]
    assert packet==d(0xf0)*2+bytes((0x82,code,0xff))+d(0x70)*3+d(0x50)*8+d(0x70)*3+d(0xf0)*2
    return packet+b'\x83\x83\x81'+INPUT
def main():
    if sys.argv[1:]!=['--page03-26'] or not __debug__:
        raise SystemExit('Use --page03-26')
    import ftd2xx as ft
    devices=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    print(datetime.now().astimezone().isoformat(),devices)
    assert len(devices)==1
    item=devices[0]
    assert item['location']==26 and item['type']==8 and item['id']==0x04036014 and not item['flags']&1
    codes=[0,255,85,170]+[x^(1<<i) for x in (0,255) for i in range(8)]+[128]
    packets=[(c,write_frame(c)) for c in codes]
    dst=Path(__file__).resolve().parents[1]/'04-原始数据'/f'host-write-{time.time_ns()}.csv'
    with dst.open('x',newline='',encoding='ascii') as f:
        print(dst)
        log=csv.writer(f)
        log.writerow(['requested','host_c_1','host_c_2','idle_d'])
        dev=ft.open(item['index'])
        try:
            assert dev.getDeviceInfo()['description']==item['description']
            dev.setTimeouts(1000,1000)
            dev.setBitMode(0,0)
            dev.setBitMode(0,2)
            time.sleep(.05)
            dev.setLatencyTimer(2)
            dev.purge()
            try:
                if send(dev,d(IDLE)+INPUT+b'\xaa',2)!=b'\xfa\xaa':
                    raise IOError('MPSSE sync')
                for c,p in packets:
                    a,b,v=send(dev,p,3)
                    log.writerow((c,a,b,v))
                    if (a,b,v&0xf0)!=(c,c,0xf0):
                        raise IOError((c,a,b,v))
            finally:
                dev.write(INPUT+d(IDLE)+b'\x87')
        finally:
            dev.close()
    print('21/21 host drive checks OK. No SRAM readback, no DAC update.')
if __name__=='__main__':
    main()
