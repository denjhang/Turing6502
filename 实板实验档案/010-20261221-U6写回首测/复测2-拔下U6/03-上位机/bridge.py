"""Wave ROM 040 ONLY, no U6, location 26."""
import time,csv,sys,hashlib
from pathlib import Path
from contextlib import contextmanager
from audio import INPUT, d, frame, send
from capture import capture
from audio import IDLE
ROOT=Path(__file__).resolve().parent
OUT=ROOT.parent/'04-原始数据'
def packet(code, enable):
    # CE/OE/WE/CS. Release C before enabling output. Probe twice.
    sel = d(0x70)
    pulse = d(0x50 if enable else 0x70)
    return (d(IDLE)*2 + bytes([0x82,code,255]) + sel*3 + pulse*8 + sel*3
            + d(IDLE)*2 + INPUT + d(IDLE)*2 + sel*2 + d(0x30)*8
            + b'\x83' + d(0x30)*8 + b'\x83' + sel*2 + d(IDLE)*2)

@contextmanager
def board():
    import ftd2xx as ft
    ports=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    if not __debug__ or len(ports)!=1:raise RuntimeError('bridge')
    p=ports[0]
    if (p['location'],p['type'],p['id'])!=(26,8,0x04036014) or p['flags']&1:raise RuntimeError(p)
    dev=ft.open(p['index'])
    try:
        if dev.getDeviceInfo()['description']!=p['description']:raise IOError('changed')
        dev.setTimeouts(2500,2500)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        time.sleep(.05)
        dev.setLatencyTimer(2)
        dev.purge()
        try:
            assert send(dev,d(240)+INPUT+b'\xaa',2)==b'\xfa\xaa'
            assert send(dev,frame(129),2)==b'\x81\x81'
            assert send(dev,b'\x8a\x97\x8d\x86\x1d\x00'+d(240)+INPUT+b'\xaa',2)==b'\xfa\xaa'
            yield dev
            assert send(dev,frame(129),2)==b'\x81\x81'
        finally:dev.write(d(240)+INPUT+b'\x87')
    finally:dev.close()
