"""Phase5 page 02 ONLY. D4=A0 D5=WE# D6=OE# D7=CE#. C is DQ.
Default is a software test. The USB run overwrites SRAM bytes 0 and 1.
"""
import argparse
import csv
import time
from pathlib import Path

WE, OE, CE = 0x20, 0x40, 0x80
IDLE = WE | OE | CE


def pins(v):
    return bytes([0x80, v, 0xf0])


def data(v=None):
    return bytes([0x82, 0 if v is None else v, 0 if v is None else 255])


def cycle(address, value=None):
    if address not in (0, 1):
        raise ValueError('Only A0 is wired')
    a = address << 4
    idle = pins(IDLE | a)
    selected = pins(WE | OE | a)
    if value is None:
        # Ensure input first. OE# can fall only after C releases the bus.
        return data() + idle*2 + selected + pins(WE | a)*8 + b'\x83\x83' + selected*2 + idle
    # Establish address/data before WE# falls; keep data beyond the rising edge.
    return idle*2 + data(value) + selected*3 + pins(OE | a)*8 + selected*3 + idle*2 + data()


class Bus:
    def __init__(self, dev):
        self.dev = dev

    def send(self, payload, size):
        payload += b'\x87'
        if self.dev.write(payload) != len(payload):
            raise IOError('Short MPSSE write')
        reply = self.dev.read(size)
        if len(reply) != size:
            raise IOError('Short MPSSE reply')
        return reply

    def start(self):
        if self.send(data()+pins(IDLE)+b'\xaa', 2) != b'\xfa\xaa':
            raise IOError('MPSSE sync failed')

    def write(self, addr, value):
        # A low-port read fences the write and checks D4-D7 at idle.
        if self.send(cycle(addr, value)+b'\x81', 1)[0] & 0xf0 != IDLE | (addr << 4):
            raise IOError('D4-D7 idle readback mismatch')

    def read(self, addr):
        x,y = self.send(cycle(addr),2)
        if x!=y:
            raise IOError(f'Unstable RAM[{addr}]: {x:02X}/{y:02X}')
        return x

    def release(self):
        self.dev.write(data()+pins(IDLE)+b'\x87')


def exercise(bus, rounds, log):
    def expect(stage, n, addr, expected):
        value = bus.read(addr)
        log([stage,n,addr,f'{expected:02X}',f'{value:02X}'])
        if value != expected:
            raise ValueError(f'{stage} {n} RAM[{addr}]: expected {expected:02X}, got {value:02X}')
        return value

    # Complementary patterns, walking one, walking zero. Both locations must retain.
    patterns = [0,255,0x55,0xaa]+[x^(1<<i) for x in (0,255) for i in range(8)]
    for i,x in enumerate(patterns):
        bus.write(0,x)
        bus.write(1,x^255)
        expect('pattern',i,0,x)
        expect('pattern',i,1,x^255)
    bus.write(0,0xfe)
    bus.write(1,0xa5)
    for i in range(rounds):
        before = expect('before',i,0,(0xfe+i)&255)
        # The actual SRAM read is the operand. The expected sequence is independent.
        bus.write(0,(before+1)&255)
        expect('after',i,0,(0xff+i)&255)
        expect('guard',i,1,0xa5)
    return rounds


class Model:
    """Decode actual host command bytes. Only stable logic levels are modeled."""
    def __init__(self, fault=''):
        self.mem=[0x12,0x34]
        self.lo=0xe0
        self.drive=False
        self.fault=fault
        self.writes=0

    def write(self, buf):
        self.reply=bytearray()
        i=0
        while i<len(buf):
            op=buf[i]
            i+=1
            if op in (0x80,0x82):
                v,m=buf[i:i+2]
                i+=2
                if op==0x80:
                    assert m==0xf0 and v&15==0
                    if self.lo&0x20==0 and v&0x20:
                        assert self.drive and v==self.lo|0x20
                        if self.fault!='lost':
                            self.mem[self.addr()]=self.val
                        self.writes+=1
                    self.lo=v
                else:
                    assert m in (0,255) and self.lo&0xe0==0xe0
                    self.drive=bool(m)
                    self.val=v
            elif op==0x81:
                self.reply.append(self.lo)
            elif op==0x83:
                assert self.lo&0xe0==0x20 and not self.drive
                self.reply.append(self.mem[self.addr()] & (0xfd if self.fault=='dq1' else 255))
            elif op==0xaa:
                self.reply.extend(b'\xfa\xaa')
            else:
                assert op==0x87
            assert self.lo&0xe0 in (0xe0,0x60,0x40,0x20)
            if self.lo&0xe0==0x20:
                assert not self.drive
            if self.lo&0xe0==0x40:
                assert self.drive
        return len(buf)

    def addr(self):
        return 0 if self.fault=='alias' else (self.lo>>4)&1

    def read(self,n):
        assert len(self.reply)==n
        return bytes(self.reply)


def selftest(rounds):
    for fault in ('','alias','lost','dq1'):
        sim=Model(fault)
        bus=Bus(sim)
        try:
            bus.start()
            exercise(bus,rounds,lambda row:None)
        except ValueError as exc:
            if not fault:
                raise
            print('Detected',fault,exc)
        else:
            if fault or sim.writes!=42+rounds:
                raise AssertionError(fault)
            print(f'Model only: {rounds} increments, 20 pattern pairs, no double drive in commanded states')
        finally:
            bus.release()
        assert sim.lo==0xe0 and not sim.drive


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    g=cli.add_mutually_exclusive_group()
    g.add_argument('--list',action='store_true')
    g.add_argument('--ram-location',type=int)
    cli.add_argument('--rounds',type=int,default=256)
    args=cli.parse_args()
    if args.rounds<1:
        cli.error('rounds must be positive')
    if args.ram_location is None and not args.list:
        selftest(args.rounds)
        return
    import ftd2xx as ft
    devices = [ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    if args.list:
        for d in devices:
            print(d)
        return
    match=[d for d in devices if d['location']==args.ram_location and d['type']==8
           and d['id']==0x04036014 and not d['flags']&1]
    if len(match)!=1:
        cli.error('Select one idle FT232H at its current USB location')
    target=match[0]
    path=Path(__file__).with_name(f'ram-{time.time_ns()}.csv')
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
        bus=Bus(dev)
        try:
            bus.start()
            with path.open('x',newline='',encoding='ascii') as f:
                print(path,flush=True)
                log=csv.writer(f)
                log.writerow(['stage','index','address','want_hex','read_hex'])
                def record(row):
                    log.writerow(row)
                    f.flush()
                    if row[0]=='after' and row[1]<4:
                        print('RAM[0] read back',row[-1],flush=True)
                print('Verified PC increments:',exercise(bus,args.rounds,record))
        finally:
            bus.release()
    finally:
        dev.close()


if __name__=='__main__':
    main()
