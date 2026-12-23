"""015D BWV846. FT232H outbound GPIO only, no USB audio and no read commands."""
import os, sys, time, argparse, gc, statistics, ctypes
from pathlib import Path
import numpy as np
from play import root, FS, D, C, release, slot, audit
import time_share
from loop import duration,stop

# One hardware sample per slot. D2 always rises with the payload stable.
PERIOD=8_000_000
COUNT=FS*PERIOD//10**9
assert COUNT==1344 and COUNT%4==0 and duration*FS%COUNT==0
clock=time.perf_counter_ns
idle=D(236)
def pure(x,v):
    a=audit('sync',x,v,slot('sync',x,v))
    # Strip opcodes only; a data byte may itself have value 0x83.
    out=bytearray(); i=reads=0
    while i<len(a):
        if a[i]==0x83:
            reads+=1
            i+=1
        else:
            assert a[i] in (0x80,0x82)
            out+=a[i:i+3]
            i+=3
    assert reads==2 and len(out)==84
    assert out.endswith(release+idle*2)
    return bytes(out)

def build():
    # Cache address + gain pairs, never PCM. No MIDI parsing in the send loop.
    song=np.empty((duration*FS,),np.uint16)
    for j in range(0,duration,2):
        ph,g=time_share.schedule(j,2)
        a=song[j*FS:(j+2)*FS]
        for lane in range(4):
            key=ph[lane,lane::4].astype(np.uint16)
            gain=np.rint(15*g[lane,lane::4]).astype(np.uint16)
            assert 64<=key.min()<=key.max()<=95 and gain.max()<=15
            a[lane::4]=(key-64)*16+gain
    song=song.reshape(-1,COUNT)
    table=[pure(x,v) for x in range(64,96) for v in range(16)]
    # Repeat only an already stable idle output. No extra latch/clock edges.
    tables=[np.frombuffer(b''.join(s+idle*i for s in table),'u1').reshape(512,-1) for i in range(6)]
    return song,tables

def wait_until(deadline):
    # On this Windows Python time.sleep uses a high resolution waitable timer.
    remaining=deadline-clock()
    if remaining>300_000:time.sleep((remaining-160_000)*1e-9)
    while clock()<deadline:pass

def send(dev,cmd):
    if dev.write(cmd)!=len(cmd): raise IOError('short FT_Write')

def calibrate(dev):
    # Quiet calibration. No new edge on D2/D4; all bus drivers released.
    cmd=idle*(28*COUNT)
    samples=[]
    for _ in range(48):
        t=clock()
        send(dev,cmd)
        samples.append(clock()-t)
    return statistics.median(samples[8:])

def play(dev,folder,song,tables,start):
    base=calibrate(dev)
    print('idle transfer ms',round(base/1e6,4),flush=True)
    # Aim for a full FIFO without setting a sleep between every slot.
    estimate=base/(28*COUNT)
    blocks=len(song)
    pos=round(start*FS/COUNT)%blocks
    timer=clock()
    tick=prev=timer
    sent=skipped=0
    stamp=timer
    trace=[]
    with (folder/'timer.csv').open('w') as log:
        log.write('block,song_block,write_ms,gap_ms,late_ms,extra_commands,skip_blocks\n')
        while True:
            if sent%8==0 and stop.exists():break
            now=clock()
            # Limit catch-up after a Windows or USB stall. Always skip whole
            # four-voice frames. Never replay the backlog as a burst of notes.
            jump=max(0,(now-tick-PERIOD//2)//PERIOD)
            if jump:
                tick+=jump*PERIOD
                pos=(pos+jump)%blocks
                skipped+=jump
            slack=tick-now
            # Small phase lock corrections only on the stable idle portion.
            ideal=(PERIOD-75_000+max(-180_000,min(180_000,slack//4)))/estimate
            extra=int(max(0,min(COUNT*5,round(ideal)-COUNT*28)))
            n,cut=divmod(extra,COUNT)
            cut=(cut//4)*4
            a=song[pos]
            if cut:
                data=tables[n+1][a[:cut]].tobytes()+tables[n][a[cut:]].tobytes()
            else:data=tables[n][a].tobytes()
            # QPC absolute deadline, no accumulated relative sleep error.
            wait_until(tick-90_000)
            t0=clock()
            send(dev,data)
            end=clock()
            unit=(end-t0)/(len(data)//3)
            if .85*estimate<unit<1.15*estimate:
                estimate+=.04*(unit-estimate)
            trace.append((sent,pos,(end-t0)/1e6,(t0-prev)/1e6,(end-tick-PERIOD)/1e6,extra,jump))
            prev=end
            pos=(pos+1)%blocks
            tick+=PERIOD
            sent+=1
            if sent%250==0 or sent==1:
                log.writelines('%d,%d,%.4f,%.4f,%.4f,%d,%d\n'%q for q in trace)
                log.flush()
                trace.clear()
                if sent==1 or sent%1250==0:
                    print(time.strftime('%H:%M:%S'),'song',round(pos*.008,3),'sent',sent,'skipped',skipped,'TX only',flush=True)
        log.writelines('%d,%d,%.4f,%.4f,%.4f,%d,%d\n'%q for q in trace)

def run(song,tables,start,restore):
    import ftd2xx as ft
    target,=[t for t in (ft.getDeviceInfoDetail(i,update=False) for i in range(ft.createDeviceInfoList()))
             if t['location']==26 and t['id']==0x04036014 and t['type']==8 and not t['flags']&1]
    folder=root/'纯写循环'/str(time.time_ns())
    folder.mkdir(parents=True)
    print('015D TX only',os.getpid(),folder,flush=True)
    quiet=pure(80,0)+idle*32
    dev=ft.open(target['index'])
    try:
        dev.setTimeouts(1000,2500)
        dev.setBitMode(0,0)
        dev.setBitMode(0,2)
        time.sleep(.05)
        dev.purge()
        send(dev,release+D(232)*8+b'\x8a\x97\x8d\x86\x1d\x00')
        try:
            send(dev,quiet)
            time.sleep(.25)
            gc.disable()
            play(dev,folder,song,tables,start)
        finally:
            gc.enable()
            send(dev,quiet)
            if restore is not None:
                def d(code):return D(code|4)*8
                send(dev,d(232)+C(restore)+d(104)+d(72)+d(104)+d(232)+release+idle*32)
            time.sleep(.04)
    finally:dev.close()
    print('Muted / closed. TX only, no readback.',flush=True)

if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--wired-26',action='store_true')
    arg.add_argument('--standby',action='store_true')
    args=arg.parse_args()
    if not __debug__:raise RuntimeError('assertions required')
    song,tables=build()
    print('READY',song.shape,'slots',song.size,'bytes',song.nbytes,flush=True)
    if args.wired_26:
        start=0
        restore=None
        if args.standby:
            go=root/('start-'+str(os.getpid())+'.flag')
            end=time.monotonic()+180
            while not go.exists():
                if time.monotonic()>end:raise TimeoutError('handover timed out')
                time.sleep(.025)
            start,val=go.read_text().strip().split()
            start=float(start)
            restore=int(val,16)
            assert 0<=start<duration and 0<=restore<256
        if not stop.exists():run(song,tables,start,restore)
