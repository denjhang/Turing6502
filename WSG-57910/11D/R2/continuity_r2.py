"""S11D R2 only. Silent live SRAM check. Never drive C6 or C7."""
from pathlib import Path
import argparse
import sys
import time
import datetime

from port_r2 import R2Port, low
from small_patch import DIGIT_CODES

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"11B"))
from bench import transport

def frozen(p,c):
    raw = [p.read_byte(c,j) for j in range(6)]
    if any(x>>4 for x in raw[:5]) or raw[5]:
        raise IOError(("expected K=0 and mute",c,raw))
    return sum(x << (4*j) for j,x in enumerate(raw[:5]))

def measure(p,c,mode,seconds):
    start = frozen(p,c)
    if frozen(p,c)!=start:
        raise IOError(("not stationary",c))
    count = 0
    t0 = time.perf_counter_ns()
    p.request(c,0,DIGIT_CODES[0][1])
    t1 = time.perf_counter_ns()
    if mode == "idle":
        time.sleep(seconds)
    else:
        while time.perf_counter_ns()-t1 < seconds*1e9:
            if mode == "pitch":
                p.request(c,0,DIGIT_CODES[0][1])
            elif mode == "wave":
                p.request(c,5,0)
            elif mode == "other":
                p.request((c+1)%4,5,0)
            elif mode == "read":
                bit = count % 4
                if p.request(c,0,124+bit) != int(bit==0):
                    raise IOError(("read mismatch",c,count))
            count += 1
    t2 = time.perf_counter_ns()
    p.request(c,0,DIGIT_CODES[0][0])
    t3 = time.perf_counter_ns()
    stop = frozen(p,c)
    if frozen(p,c)!=stop:
        raise IOError(("stop moved",c))
    delta = (stop-start)&0xfffff
    if not delta or t3-t0 > 20e9:
        raise IOError(("no increment or possible wrap",delta))
    lo,hi = (t2-t1)/delta/1000,(t3-t0)/delta/1000
    print(c,mode,count,start,stop,delta,t0,t1,t2,t3,f"{lo:.6f}",f"{hi:.6f}",flush=True)

def run(location,seconds):
    print(datetime.datetime.now().isoformat(),"S11D R2 FT232H",location,flush=True)
    with transport(location,fast=True) as tx:
        p = None
        try:
            p = R2Port(tx)
            p.silent_check()
            print("ch mode requests start stop increments t0_ns t1_ns t2_ns t3_ns min_us max_us")
            for c in range(4):
                for mode in ("idle","pitch","wave","other","read"):
                    measure(p,c,mode,seconds)
        finally:
            if p and not p.fault:
                for c in range(4):
                    p.request(c,5,0)
                    p.set_step(c,0)
                print("muted, K=0, phases:",[frozen(p,c) for c in range(4)])
            else:
                tx(low(128),0)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rewired-r2-location",type=int,required=True)
    parser.add_argument("--seconds",type=float,default=.6)
    args = parser.parse_args()
    if not .1 <= args.seconds <= 10:
        parser.error("use 0.1 to 10 seconds per window")
    run(args.rewired_r2_location,args.seconds)
