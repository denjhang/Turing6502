"""Phase5 sheet 03. Standalone. No USB access unless --list or --audio-location is given."""
import argparse
import csv
import time
from pathlib import Path

IDLE = 0xf0  # D7..D4 = CE#, OE#, WE#, DAC CS#. All inactive.

def d(value):
    return bytes([0x80,value,0xf0])

INPUT = b'\x82\x00\x00'

def frame(code):
    # A0 is tied low. Keep DAC CS# high until RAM has driven a stable byte.
    select = d(0x70)
    write = (d(IDLE)*2 + bytes([0x82,code,0xff]) + select*3
             + d(0x50)*8 + select*3 + d(IDLE)*2 + INPUT)
    read = (d(IDLE)*2 + select*2 + d(0x30)*8 + b'\x83'
            + d(0x20)*4 + d(0x30)*4 + b'\x83' + select*2 + d(IDLE)*2)
    return write + read

def send(dev, packet, n):
    payload = packet + b'\x87'
    if dev.write(payload) != len(payload):
        raise IOError('Short MPSSE write')
    reply = dev.read(n)
    if len(reply) != n:
        raise IOError('Short MPSSE reply')
    return reply

def sample(dev, code, log):
    a,b=send(dev,frame(code),2)
    log([time.perf_counter_ns(),code,a,b])
    if a!=code or b!=code:
        raise IOError(f'RAM read mismatch: sent {code:02X}, before DAC CS# {a:02X}, after DAC CS# {b:02X}')

def run(dev, mode, log):
    if send(dev, INPUT+d(IDLE)+b'\xaa',2)!=b'\xfa\xaa':
        raise IOError('MPSSE sync failed')
    sample(dev,128,log)
    if mode=='dc':
        for code in (0,64,128,192,255,128):
            sample(dev,code,log)
            print(f'{code:02X}   U8-1 current output: check external I/V stage. U8-15 = +5 V reference.',flush=True)
            time.sleep(4)
        return
    # USB and the host scheduler set the real rate. Never catch up with a burst.
    for hz in (125,250):
        print('Square wave target (Hz)',hz,flush=True)
        half=0.5/hz
        late=0
        start=deadline=time.perf_counter()
        for k in range(4*hz):
            sample(dev,136 if k%2==0 else 120,log)
            deadline+=half
            now=time.perf_counter()
            if now>deadline:
                late+=1
                deadline=now
            elif deadline-now>0.001:
                time.sleep(deadline-now-0.0006)
            while time.perf_counter()<deadline:
                pass
        elapsed=time.perf_counter()-start
        print('Host cycles/s %.2f, overruns %d (not a DAC measurement)'%(2*hz/elapsed,late))
        sample(dev,128,log)
        time.sleep(.35)


def decode(payload, stale=False):
    # Simulate settled levels only. SRAM may drive DQ only while C is input.
    state=0xf0
    ram=cpu=None
    latches=writes=0
    reads=[]
    held=None
    i=0
    while i<len(payload):
        op=payload[i]
        i+=1
        if op==0x83:
            assert state==0x30 and cpu is None
            reads.append(ram)
            continue
        v,m=payload[i:i+2]
        i+=2
        if op==0x82:
            assert state==0xf0 and m in (0xff,0)
            cpu=v if m else None
            continue
        assert op==0x80 and m==0xf0 and v in (0xf0,0x70,0x50,0x20,0x30)
        if v==0x50:
            assert cpu is not None and state in (0x70,0x50)
        if v in (0x20,0x30):
            assert cpu is None
        if state==0x50 and v!=state:
            assert v==0x70
            ram=(cpu^1) if stale else cpu
            writes+=1
        if not v & 0x10:  # D4 selects DAC. WR# is wired low.
            assert v == 0x20  # RAM enabled, reading with WE# high
            assert state in (0x30,0x20) and ram is not None and reads==[ram]
            held=ram
        if state==0x20 and v!=state:
            assert v==0x30 and held==ram
            latches+=1
        if state==0x30 and v==0x70:
            assert reads==[held,held] and latches==1
        state=v
    assert cpu is None and state==0xf0 and latches==writes==1 and reads==[held,held]
    return held

def selftest():
    if not __debug__:
        raise SystemExit('Use Python without -O')
    for code in range(256):
        assert decode(frame(code))==code
        assert decode(frame(code),stale=True)==code^1
    for corrupt in [frame(0).replace(d(0x20),d(0x30)),
                    frame(0).replace(d(0x20)+d(0x30),d(0x20)+d(0x70)),
                    frame(0).replace(INPUT,b'\x82\x00\xff')]:
        try:
            decode(corrupt)
        except AssertionError:
            continue
        raise AssertionError('Failed to detect missing latch pulse or bus conflict')
    print('Offline: 256 codes, one SRAM write, two reads, one TLC7524 CS# pulse per frame.')
    print('Bad RAM data reaches DAC. Missing CS#, early RAM release and double-drive rejected.')
    print('No USB transactions. No physical timing, logic thresholds or analog output tested.')


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    g=cli.add_mutually_exclusive_group()
    g.add_argument('--list',action='store_true')
    g.add_argument('--audio-location',type=int)
    cli.add_argument('--mode',choices=('dc','tone'),default='dc')
    args=cli.parse_args()
    if args.audio_location is None and not args.list:
        selftest()
        return
    import ftd2xx as ft
    devices=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    if args.list:
        for dsc in devices:
            print(dsc)
        return
    match=[x for x in devices if x['location']==args.audio_location and x['type']==8
           and x['id']==0x04036014 and not x['flags']&1]
    if len(match)!=1:
        cli.error('Select one idle FT232H at its current USB location')
    target=match[0]
    path=Path(__file__).with_name(f'audio-{args.mode}-{time.time_ns()}.csv')
    dev=ft.open(target['index'])
    try:
        info=dev.getDeviceInfo()
        if any(info[k]!=target[k] for k in ('type','id','description','serial')):
            raise RuntimeError('FT232H device changed')
        dev.setTimeouts(1000,1000)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        time.sleep(.05)
        dev.setLatencyTimer(2)
        dev.purge()
        try:
            with path.open('x',newline='',encoding='ascii') as f:
                print(path,flush=True)
                log=csv.writer(f)
                log.writerow(['host_ns','requested','ram_before_dac_cs','ram_after_dac_cs'])
                run(dev,args.mode,log.writerow)
        finally:
            dev.write(INPUT+d(IDLE)+b'\x87')
    finally:
        dev.close()


if __name__=='__main__':
    main()
