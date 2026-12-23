"""Phase5 page 02. Two byte test with one fixed guard and one PC-updated byte."""
import csv,sys,time
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
import ram

def hw():
    import ftd2xx as ft
    devices=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    assert len(devices)==1
    d=devices[0]
    assert d["location"]==26 and d["id"]==0x04036014 and d["type"]==8 and not d["flags"]&1
    print(d)
    dev=ft.open(d['index'])
    try:
        assert dev.getDeviceInfo()['description']==d['description']
        dev.setTimeouts(1000,1000)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        time.sleep(.05)
        dev.setLatencyTimer(2)
        dev.purge()
        bus=ram.Bus(dev)
        try:
            bus.start()
            with (here/'reverse.csv').open('x',encoding='ascii',newline='') as f:
                out=csv.writer(f)
                out.writerow('step,index,guard0_before,ram1_before,written1,ram1_after,guard0_after'.split(','))
                for step in (1,3,17,127,255):
                    start=0xFE
                    guard=0x5A
                    bus.write(0,guard)
                    bus.write(1,start)
                    for i in range(256):
                        gb=bus.read(0)
                        before=bus.read(1)
                        if gb!=guard or before!=(start+i*step)%256:
                            raise IOError((step,i,gb,before))
                        val=(before+step)%256
                        bus.write(1,val)
                        after=bus.read(1)
                        ga=bus.read(0)
                        out.writerow([step,i,gb,before,val,after,ga])
                        if ga!=guard or after!=(start+(i+1)*step)%256:
                            raise IOError((step,i,ga,after))
                    print('RAM[1] step',step,'256 verified, guard RAM[0] 5A')
                time.sleep(1)
                assert (bus.read(0),bus.read(1))==(0x5A,0xFE)
                print('1 second selected-off retention read 5A FE')
        finally:
            bus.release()
    finally:
        dev.close()

if __name__=='__main__':
    if not __debug__ or sys.argv[1:]!=['--page02-location26']:
        raise SystemExit('Page 02 only. Overwrites RAM 0 and 1. Requires --page02-location26.')
    hw()
