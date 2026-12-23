"""D3 writeback board. C inputs, D5 high throughout. No SRAM writes."""
from pathlib import Path
from collections import Counter
import time,csv,argparse
import writeback as w

def probe(dev,writer,rounds,hold,clocks,compare=False):
    counts={}
    if compare:
        # Same starting byte and dead time for both traces. Vary only D3.
        for i in range(rounds):
            for ctrl in ([w.IDLE,w.NEXT] if i%2==0 else [w.NEXT,w.IDLE]):
                stage='off' if ctrl==w.IDLE else 'on'
                payload=w.state(w.IDLE)+w.state(w.READ,32)+b'\x83'+w.state(w.IDLE,8)
                payload+=w.state(ctrl,1)+b'\x83'*64+b'\x81'+w.state(w.IDLE)
                data=w.send(dev,payload,66)
                if data[-1]&0xf8!=ctrl:raise ValueError('D port')
                t=time.monotonic_ns()
                for j,c in enumerate(data[:-1]):
                    writer.writerow([t,i,stage,j-1,f'{ctrl:02X}',f'{data[-1]:02X}',f'{c:02X}'])
                    counts.setdefault((stage,j-1),Counter())[f'{c:02X}']+=1
        for j in [-1,0,1,3,7,15,31,63]:
            print(j,*(str(counts[s,j]) for s in ('off','on')))
        return
    def read(stage,ctrl,n=16):
        assert ctrl & 0x20 and (ctrl & 8 or ctrl & 0x40)
        data=w.send(dev,w.state(ctrl,hold)+(w.state(ctrl)+b'\x81\x83')*n,2*n)
        t=time.monotonic_ns()
        for j,(d,c) in enumerate(zip(data[::2],data[1::2])):
            writer.writerow([t,i,stage,j,f'{ctrl:02X}',f'{d:02X}',f'{c:02X}'])
            counts.setdefault(stage,Counter())[f'{d:02X}/{c:02X}']+=1
            if d&0xf8!=ctrl:raise ValueError(f'{stage} expected {ctrl:02X} read {d:02X}')
    for i in range(rounds):
        read('idle',w.IDLE)
        read('ram',w.READ)
        if clocks:
            read('latch',w.CLOCK)
            read('ram_hold',w.READ)
        read('idle_after_ram',w.IDLE)
        read('u6_alone',w.NEXT)
        read('u6_sram_selected',w.SETUP)
        read('u6_again',w.NEXT)
        read('idle_after_rom',w.IDLE)
        read('ram_again',w.READ)
        read('end',w.IDLE,2)
    for stage,v in counts.items():print(stage,sum(v.values()),v.most_common(6))

if __name__=='__main__':
    import ftd2xx as ft
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--location',type=int,required=True)
    ap.add_argument('--rounds',type=int,default=16)
    ap.add_argument('--hold',type=int,default=64)
    ap.add_argument('--no-clock',action='store_true')
    ap.add_argument('--compare',action='store_true')
    a=ap.parse_args()
    ports=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    target,=[p for p in ports if p['location']==a.location and p['type']==8 and p['id']==0x04036014 and not p['flags']&1]
    dev=ft.open(target['index'])
    try:
        if any(dev.getDeviceInfo()[key]!=target[key] for key in ('type','id','description','serial')):
            raise RuntimeError('FT232H changed')
        dev.setTimeouts(2500,2500)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        try:
            time.sleep(.05)
            dev.setLatencyTimer(2)
            dev.purge()
            if w.send(dev,w.C_INPUT+w.state(w.IDLE)+b'\xaa',2)!=b'\xfa\xaa':
                raise IOError('MPSSE sync')
            tag='compare' if a.compare else f'probe-{a.hold}'
            path=Path(__file__).with_name(f'{tag}-{time.time_ns()}.csv')
            print(path)
            with path.open('x',newline='') as f:
                writer=csv.writer(f)
                writer.writerow(['monotonic_ns','round','stage','sample','ctrl','D','C'])
                probe(dev,writer,a.rounds,a.hold,not a.no_clock,a.compare)
        finally:
            dev.write(w.C_INPUT+w.state(w.IDLE)+b'\x87')
    finally:
        dev.close()
