"""014F buffered VMID. Dual TLC7524, D6=U7 CS#, D5=WR#. No 4066."""
from volume_commands import volume_commands, verify
import argparse, hashlib, json, time, wave
from pathlib import Path
import numpy as np
from capture import capture
import step as w

ROOT=Path(__file__).resolve().parents[1]
ROM=(ROOT/'ROM/U4_SST39SF040_TEST8x32.bin').read_bytes()
if hashlib.sha256(ROM).hexdigest()!='26d1387ab046e06ad5395ccf3fb93dcbab93f843163627ccdb5d9d51754477fb':
    raise ValueError('Unexpected local waveform file')
SINE=np.array(list(ROM[:32]))
def d(ctrl):
    if ctrl not in (248,120,88,56,40): raise ValueError(ctrl)
    return bytes([128,ctrl,255])

def write_only(v):
    # D3=1 inhibits U6. OE high before C drives. Disable RAM before releasing C.
    return d(248)*2+bytes([130,v,255])+d(120)*2+d(88)*3+d(120)*2+d(248)+w.C_INPUT+d(248)

def frame(v):
    # Sample SRAM before and after the CP rising edge. Leave CP high.
    return write_only(v)+d(120)+d(56)*3+b'\x83'+d(40)*2+d(56)*2+b'\x83'+d(120)+d(248)

LUT=np.frombuffer(b''.join(frame(j) for j in range(256)),np.uint8).reshape(256,-1)
def sample(dev,v):
    if w.send(dev,frame(v),2)!=bytes([v,v]): raise IOError('single SRAM write/read failed')

def audio(p):
    with wave.open(str(p/'capture.wav')) as f:
        if f.getparams()[:3]!=(2,2,48000):raise IOError('capture format')
        x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2).astype(float)
    log=json.loads((p/'log.json').read_text())
    if len(x)<48000*log[-1]['u']: raise IOError('short capture')
    print('peak',abs(x).max(axis=0),'clips',int((abs(x)>=32767).sum()))
    return x,log

def gain(dev,v):
    seq=volume_commands(v)
    assert verify(seq,0)==[v]
    if w.send(dev,seq+bytes([129]),1)!=bytes([232]):raise IOError('gain idle mismatch')

def play(mode, rows):
    import ftd2xx as ft
    ports=[ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList())]
    target,=[t for t in ports if t['location']==26 and t['type']==8 and t['id']==0x04036014 and not t['flags']&1]
    p=ROOT/'记录'/str(time.time_ns())
    p.mkdir(parents=True)
    print(p,flush=True)
    (p/'mode.txt').write_text(mode)
    dev=ft.open(target['index'])
    try:
        if any(dev.getDeviceInfo()[k]!=target[k] for k in ('type','serial','description','id')):raise IOError('changed')
        dev.setTimeouts(7000,7000)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        try:
            time.sleep(.05)
            dev.setLatencyTimer(2)
            dev.purge()
            if w.send(dev,w.C_INPUT+w.state(w.IDLE,0)+b'\x8a\x97\x8d\x86\x1d\x00\xaa',2)!=b'\xfa\xaa':raise IOError('sync')
            gain(dev,0)
            checks=[]
            initial=w.run(dev,[],checks.append)
            (p/'preflight.json').write_text(json.dumps(checks))
            idle=w.send(dev,w.state(w.IDLE,0)+b'\x81\x83'*16,32)
            (p/'idle.txt').write_text(idle.hex())
            if idle!=b'\xe8\xff'*16:raise IOError('unexpected idle '+idle.hex())
            if w.send(dev,w.state(w.READ,0)+w.state(w.CLOCK,0)+b'\x83'+d(120)*8+d(248)*8,1)!=bytes([initial]):
                raise IOError('unexpected RAM')
            try:
                for v in (0,1,16,17,0):sample(dev,v)
                stream(dev,p,rows)
            finally:
                gain(dev,0)
                sample(dev,0)
                r=w.send(dev,write_only(initial)+d(120)*4+d(56)*8+b'\x83'+d(120)*4+d(248)*8,1)
                (p/'restore.txt').write_text(f'{initial:02X} -> {r.hex()}')
                if r!=bytes([initial]):raise IOError('RAM restore')
        finally:dev.write(w.C_INPUT+w.state(w.IDLE,0)+b'\x87')
    finally:dev.close()
    return p


