"""FT232H MPSSE bench driver for WSG10 only. Dry run unless --serial is set."""
import argparse
from pathlib import Path
import time

A0, WR, RST, CS = 16, 32, 64, 128
RD = 8
IDLE = WR | RST | CS
ROOT = Path(__file__).resolve().parents[1]
VOLUME = (0x15, 0x1a, 0x1f)
WAVE = (5,10,15)
FREQ = (16,22,27)
BITS = (20,16,16)

def transaction(addr, value):
    if not (0 <= addr < 32 and 0 <= value < 16):
        raise ValueError('WSG10 requires a 5-bit index and a nibble')
    data = (addr & 16) | value
    # Change A0 and C only while WR# high. Idle with CS# high.
    addr &= 15
    return [(IDLE,addr),(RST|WR,addr),(RST,addr),(RST|WR,addr),
            (RST|WR|A0,data),(RST|A0,data),(RST|WR|A0,data),(IDLE,data)]

def packet(low,high,mask=31,reading=False):
    if reading and (mask or low & (CS|WR) != (CS|WR)):
        raise ValueError('Release C and deselect writes first')
    return bytes([0x80,low | (0 if reading else RD),0xf8,0x82,high,mask,0x81,0x83,0x87])

def tone(ch,hz,wave,vol,clock):
    n=BITS[ch]
    step=round(hz*(1<<n)*96/clock)
    if not (0<step<(1<<(n-1)) and 0<=wave<8 and 0<=vol<16):
        raise ValueError('frequency, wave or volume out of range')
    regs=[(VOLUME[ch],0),(WAVE[ch],wave)]
    regs += [(FREQ[ch]+i,(step>>(i*4))&15) for i in range(n//4)]
    regs.append((VOLUME[ch],vol))
    return regs

def init_regs():
    return [(a,0) for a in (*VOLUME,*(i for i in range(16,32) if i not in VOLUME),*range(16))]

def demo(clock=9216000):
    regs=init_regs()
    for ch,hz in enumerate([440,554.365,659.255]):
        regs += tone(ch,hz,ch,6,clock)
    return regs+[(reg,0) for reg in VOLUME]

def emit_vectors(clock=9216000):
    # Replay the MPSSE bytes as pin transitions, not as abstract register writes.
    out=ROOT/'build'/('ft232h.txt' if clock==9216000 else f'ft232h_{clock}.txt')
    out.parent.mkdir(exist_ok=True)
    lines=[]
    for a,v in demo(clock):
        for j,(lo,hi) in enumerate(transaction(a,v)):
            b=packet(lo,hi)
            assert b[0::3][:2]==bytes([128,130]) and b[2]==248 and b[5]==31
            lines.append(f'{b[1]:02x} {b[4]:02x} {a:02x} {v:02x} {int(j==5)}')
    out.write_text('\n'.join(lines)+'\n','ascii')
    return len(lines)

def devices():
    import ftd2xx as ft
    return [ft.getDeviceInfoDetail(i,update=False)
            for i in range(ft.createDeviceInfoList())]

class Port:
    def hold(self,stop=True):
        self.parked=stop
        self.pins(CS|WR|(0 if stop else RST),0)

    def special(self,slot,opcode):
        run=0 if self.parked else RST
        for c in [slot,opcode]:
            for ctrl in [CS|WR,WR,0,WR,CS|WR]:
                self.pins(run|ctrl,c)

    def step(self):
        if not self.parked: raise ValueError('pause before stepping')
        self.special(0,17)

    def read_byte(self,slot):
        if not 0<=slot<16: raise ValueError(slot)
        self.special(slot,16)
        idle=CS|WR|(0 if self.parked else RST)
        self.pins(idle,0,0)
        try:
            self.pins(idle,0,0,True)
            a=self.pins(idle,0,0,True)
            b=self.pins(idle,0,0,True)
            if a!=b: raise IOError(f'Unstable slot {slot:X}: {a:02X}/{b:02X}')
            return a
        finally:
            self.pins(idle,0,0)
            self.pins(idle,0)

    def read_reg(self,addr):
        if not 0<=addr<32: raise ValueError(addr)
        return (self.read_byte(addr&15)>>(4 if addr&16 else 0))&15

    def dump(self):
        return bytes(self.read_byte(i) for i in range(16))

    def write(self,regs):
        if self.parked: raise ValueError('resume before writing')
        for reg,val in regs:
            for lo,hi in transaction(reg,val):
                self.pins(lo,hi)

def plus_frame(before):
    after=bytearray(before)
    for start,n in [(0,5),(6,4),(11,4)]:
        phase=sum((before[start+j]&15)<<(4*j) for j in range(n))
        inc=sum((before[start+j]>>4)<<(4*j) for j in range(n))
        for j in range(n):
            after[start+j]=(before[start+j]&240)|(((phase+inc)>>(4*j))&15)
    return bytes(after)

def compare(expected,actual,label):
    if expected!=actual:
        diff=' '.join(f'{i:X}:want={x:02X},got={y:02X}' for i,(x,y) in enumerate(zip(expected,actual)) if x!=y)
        raise ValueError(f'{label} RAM mismatch {diff}')

def verify(port,steps=3):
    port.write(init_regs())
    # The increments remain zero while K is tested, so every byte is predictable.
    port.write([(i,(i*7+3)&15) for i in range(16)])
    port.hold()
    frozen=port.dump()
    compare(bytes((i*7+3)&15 for i in range(16)),frozen,'address/data')
    port.hold(False)
    inc=[15,1,0,9,3,0,1,12,8,7,0,13,15,12,10,0]
    port.write([(16+i,v) for i,v in enumerate(inc)])
    for i,v in enumerate(inc):
        if port.read_reg(16+i)!=v: raise ValueError(f'live read failed at {i:X}')
    port.hold()
    frozen=port.dump()
    compare(bytes(inc),bytes(x>>4 for x in frozen),'frequency')
    compare(frozen,port.dump(),'hold')
    for n in range(steps):
        port.step()
        actual=port.dump()
        compare(plus_frame(frozen),actual,f'frame {n+1}')
        frozen=actual
    print('PASS RAM address/data, live read, freeze and',steps,'single frames')

class Bench(Port):
    def __init__(self, serial):
        import ftd2xx as ft
        target=serial.encode('ascii')
        found=[dev for dev in devices() if dev['serial']==target and int(dev['type'])==8]
        if not serial or len(found)!=1:
            raise SystemExit('Select one FT232H serial shown by --list.')
        self.dev=ft.openEx(target)
        self.parked=False
        try:
            self.dev.setTimeouts(1000,1000)
            self.dev.setBitMode(0,0)
            self.dev.setBitMode(0,2)
            time.sleep(0.05)
            self.dev.purge()
            self.pins(IDLE & ~RST,0)
            time.sleep(0.01)
            self.pins(IDLE,0)
        except BaseException:
            self.dev.close()
            raise

    def pins(self,lo,hi,mask=31,reading=False):
        b=packet(lo,hi,mask,reading)
        if self.dev.write(b)!=len(b):
            raise IOError('short MPSSE write')
        sense=self.dev.read(2)
        if len(sense)!=2 or (sense[0]&248,sense[1]&mask)!=(b[1],hi&mask):
            raise IOError(f'FT232H pin mismatch {sense!r}, wanted D={lo:02X} C={hi:02X}')
        # Read roundtrip before sleep prevents USB coalescing short pulses.
        time.sleep(0.001)
        return sense[1]

    def close(self,mute=True):
        try:
            self.pins(IDLE,0,0)
            self.hold(False)
            if mute: self.write([(v,0) for v in VOLUME])
            self.pins(IDLE,0)
        finally:
            self.dev.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--list',action='store_true')
    p.add_argument('--serial',help='Enable physical writes only to this FT232H')
    p.add_argument('--clock',type=int,default=9216000)
    p.add_argument('--seconds',type=float,default=2.0)
    p.add_argument('--mode',choices=['tone','three','wave','probe','read','dump','verify'],default='tone')
    p.add_argument('--addr',type=lambda s:int(s,0),default=5,choices=range(32))
    p.add_argument('--hz',type=float,default=440)
    p.add_argument('--vol',type=int,choices=range(16),default=5)
    p.add_argument('--wave',type=int,choices=range(8),default=0)
    args=p.parse_args()
    if args.list:
        print(devices() or 'No FTDI device found')
        return
    if args.clock<=0 or not 0<args.seconds<=300:
        p.error('check clock and duration')
    actions=[]
    if args.mode in ('dump','read','verify'):
        if not args.serial: p.error('readback requires --serial, use test_read.py offline')
        box=Bench(args.serial)
        try:
            if args.mode=='verify': verify(box)
            elif args.mode=='read': print(f'{args.addr:02X} = {box.read_reg(args.addr):X}')
            else:
                box.hold()
                print('slots 0..F, LK:',box.dump().hex(' ').upper())
        finally:
            box.close(args.mode=='verify')
        return
    if args.mode=='probe':
        actions=[[(5,3),(21,0)]]*4
    elif args.mode=='three':
        actions=[sum((tone(i,f,i,args.vol,args.clock) for i,f in
                      enumerate((440,554.365,659.255))),[])]
    else:
        actions=[tone(0,args.hz,w,args.vol,args.clock)
                 for w in (range(8) if args.mode=='wave' else [args.wave])]
    print(f'Frame rate {args.clock/96:.3f} Hz, mode {args.mode}')
    if not args.serial:
        print('Dry run; no hardware I/O. Three-voice reference trace rows:',emit_vectors(args.clock))
        print('After init:',actions)
        return
    box=Bench(args.serial)
    try:
        box.write(init_regs())
        for block in actions:
            print('Writing',block)
            box.write(block)
            time.sleep(args.seconds)
    finally:
        box.close()

if __name__=='__main__':
    main()
