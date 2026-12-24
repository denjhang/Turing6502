"""WSG 017 S11B silent test only. Changes all 24 live SRAM bytes. No device access by default."""
from port import Port,tone
import argparse,time
from contextlib import contextmanager

def check(port):
    port.silent_init()
    try:
        for i in range(4):
            k=tone((261.625565,329.62756,391.995436,523.25113)[i])
            for j in range(5):
                port.request(i+4*j,(k>>(4*j))&15)
            port.set_wave_volume(i,i+1,0)
            for bit in range(7):
                if port.request(20+i,bit,True)!=(((i+1)<<4)>>bit)&1:
                    raise IOError(('wave/volume',i,bit))
        for loop in range(3):
            for i in range(4):
                k=port.read_k(i)
                if k!=tone((261.625565,329.62756,391.995436,523.25113)[i]):
                    raise IOError(('step',i,k))
            print('read pass',loop+1,flush=True)
    finally:
        if not port.bad:port.silent_init()

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--s11b-location',type=int)
    cli.add_argument('--rewired-s11b',action='store_true')
    args=cli.parse_args()
    if args.s11b_location is None or not args.rewired_s11b:
        print('Offline only. S11B D7/C7 are inputs. Do not run S11A drivers.')
        return
    with transport(args.s11b_location) as tx:
        check(Port(tx))
        print('static parameter readback passed, cleared. Keep monitor off until startup checked.')

@contextmanager
def transport(location, fast=False):
    """Only called after explicit rewiring and location flags. No EEPROM changes."""
    import ftd2xx as ft
    devs=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    valid=[d for d in devs if d['type']==8 and d['id']==0x04036014 and d['location']==location and not d['flags']&1]
    if len(valid)!=1:raise RuntimeError('need one idle FT232H at the requested location')
    dev=ft.open(valid[0]['index'])
    def tx(b,n):
        buf=b+(b'\x87' if n else b'')
        if dev.write(buf)!=len(buf):raise IOError('short write')
        data=dev.read(n) if n else b''
        if len(data)!=n:raise IOError('short read')
        return data
    latency=None
    try:
        timeout_ms=100 if fast else 500
        dev.setTimeouts(timeout_ms,timeout_ms)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        time.sleep(.05)
        dev.purge()
        if tx(b'\xaa',2)!=b'\xfa\xaa':raise IOError('MPSSE sync')
        if fast:
            latency=dev.getLatencyTimer()
            dev.setLatencyTimer(2)
        yield tx
    finally:
        try:
            if latency is not None:dev.setLatencyTimer(latency)
        finally:
            dev.close()
if __name__=='__main__':main()
