"""WSG Phase Writeback 040: D7 selects U2, D3 selects U6. C stays input."""
import argparse
import csv
import time
from pathlib import Path

OUTPUTS = 0xF8  # D7..3 = SRAM CE#, OE#, WE#, 374 CP, ROM CE#
IDLE, READ, CLOCK, NEXT, SETUP, WRITE = 0xE8, 0x28, 0x38, 0xE0, 0x60, 0x40
C_INPUT = b'\x82\x00\x00'
def state(bits, count=8):
    if bits not in {IDLE, READ, CLOCK, NEXT, SETUP, WRITE}:
        raise ValueError(bits)
    return bytes([0x80, bits, OUTPUTS]) * count

def sample(bits):
    return (state(bits) + b'\x83') * 2

def send(dev, payload, count):
    packet = payload + b'\x87'
    if dev.write(packet) != len(packet):
        raise IOError("Incomplete command")
    result = dev.read(count)
    if len(result) != count:
        raise IOError(f"Short reply {result.hex()}")
    return result

def run(dev, rounds, log):
    initial = None
    expected = None
    wraps = 0
    def probe(step, name, payload, want):
        a,b = send(dev, state(IDLE) + payload + state(IDLE), 2)
        log([time.monotonic_ns(), step, name, '' if want is None else f'{want:02X}', f'{a:02X}', f'{b:02X}'])
        if a != b or (want is not None and a != want):
            raise ValueError(f"{step} {name} expected {want}, read {a:02X}/{b:02X}")
        return a

    for step in range(rounds):
        # Capture RAM only while its output is still enabled. No C-bus writes.
        old = probe(step, 'ram_latch', sample(READ)+state(CLOCK)+state(READ), expected)
        if initial is None:
            initial = old
        expected = (old & 0xE0) + ((old+1) % 32)
        # Negative control: show the next code but do not pulse WE.
        probe(step, 'rom_no_write', state(NEXT)+state(SETUP)+sample(SETUP)+state(NEXT), expected)
        probe(step, 'ram_unchanged', sample(READ), old)
        # U6 drives through WE rising and the entire hold interval.
        probe(step, 'rom_write', state(NEXT)+state(SETUP)+state(WRITE)+sample(SETUP)+state(NEXT), expected)
        probe(step, 'ram_after', sample(READ), expected)
        if old & 31 == 31:
            wraps += 1
        if step < 3 or old & 31 == 31:
            print(f'{step:04d}: {old:02X} -> {expected:02X}')
    print(f'Verified {rounds} writes and {rounds} inhibited writes, {wraps} wraps, bank {initial>>5}.')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--list', action='store_true')
    mode.add_argument('--writeback-location', type=int)
    parser.add_argument('--rounds', type=int, default=256, choices=(32,256,1024))
    args=parser.parse_args()
    import ftd2xx as ft
    ports=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    if args.list:
        for p in ports: print(p)
        return
    targets=[d for d in ports if d['type']==8 and d['id']==0x04036014 and d['location']==args.writeback_location and not d['flags']&1]
    if len(targets)!=1:
        parser.error('Select one idle FT232H at its current location')
    target=targets[0]
    path=Path(__file__).resolve().with_name(f'writeback-{time.time_ns()}.csv')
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
            if send(dev, C_INPUT+state(IDLE)+b'\xaa',2)!=b'\xfa\xaa':
                raise IOError('MPSSE sync')
            if send(dev, state(IDLE)+b'\x81',1)[0]&OUTPUTS!=IDLE:
                raise IOError('Control lines not idle')
            with path.open('x',encoding='ascii',newline='') as f:
                print(path,flush=True)
                w=csv.writer(f)
                w.writerow(['monotonic_ns','step','stage','expected','read1','read2'])
                def record(row):
                    w.writerow(row)
                    f.flush()
                run(dev,args.rounds,record)
        finally:
            dev.write(C_INPUT+state(IDLE)+b'\x87')
    finally:
        dev.close()

if __name__=='__main__':
    main()
