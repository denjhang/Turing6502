"""Phase5 03. A0..14 grounded. D4 stays HIGH, DAC deselected."""
import csv, sys, time
from pathlib import Path
from audio import d, INPUT, send, IDLE

def packet(code, enable):
    # CE/OE/WE/CS. Release C before enabling output. Probe twice.
    sel = d(0x70)
    pulse = d(0x50 if enable else 0x70)
    return (d(IDLE)*2 + bytes([0x82,code,255]) + sel*3 + pulse*8 + sel*3
            + d(IDLE)*2 + INPUT + d(IDLE)*2 + sel*2 + d(0x30)*8
            + b'\x83' + d(0x30)*8 + b'\x83' + sel*2 + d(IDLE)*2)

def main():
    import ftd2xx as ft
    ports=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    if len(ports)!=1: raise RuntimeError('bridge count')
    p=ports[0]
    if (p['location'],p['type'],p['id'])!=(26,8,0x04036014) or p['flags']&1: raise RuntimeError(p)
    path=Path(__file__).resolve().parents[1]/'04-原始数据'/('memory-'+str(time.time_ns())+'.csv')
    dev=ft.open(p['index'])
    try:
        if dev.getDeviceInfo()['description']!=p['description']: raise IOError('bridge changed')
        dev.setTimeouts(800,800)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        time.sleep(.05)
        dev.setLatencyTimer(2)
        dev.purge()
        try:
            if send(dev,d(IDLE)+INPUT+b'\xaa',2)!=b'\xfa\xaa': raise IOError('sync')
            start=time.perf_counter()
            print(path.name, 'FT232H',p['location'],'CS high throughout test packets')
            with path.open('x',newline='',encoding='ascii') as f:
                log=csv.writer(f)
                log.writerow(['t_s','phase','data_sent','write_enabled','expected','read1','read2'])
                def step(tag,val,expected,enable=True):
                    a,b=send(dev,packet(val,enable),2)
                    log.writerow([time.perf_counter()-start,tag,val,int(enable),expected,a,b])
                    if (a,b)!=(expected,expected): raise IOError((tag,val,expected,a,b))
                    return b
                for i in range(256):
                    step('all',i,i)
                    step('inhibit',i^255,i,False)
                print('256 writes + 256 inhibited complement attempts OK')
                for i in range(1024):
                    v=(0x55,0xaa,0,255)[i%4]
                    step('toggle',v,v)
                print('1024 alternating writes OK')
                last=step('start',0,0)
                for i in range(4096):
                    last=step('increment',(last+1)&255,(i+1)&255)
                print('4096 PC increments, 16 wraps OK')
                step('end',128,128)
                print('Final RAM[0]=80h, elapsed',round(time.perf_counter()-start,3),'s')
        finally:
            dev.write(d(IDLE)+INPUT+b'\x87')
    finally:
        dev.close()

if __name__=='__main__' and sys.argv[1:]==['--page03-26']:
    main()
