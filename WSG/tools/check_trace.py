"""Independent, positive-logic arithmetic for the bench's initialized interval."""
from collections import deque
import csv

def require(ok,detail):
    if not ok:raise ValueError(detail)

def verify(out,wave,control):
    q=deque()
    payloads=set()
    pending=None
    reg=[[None]*16 for _ in range(2)]
    add=carry=old_msb=0
    outputs=(0,0)
    ticks=strobes=adds=serviced=overflow=0
    used=set()
    samples=[]
    final=False
    for line_no,line in enumerate((out/'events.txt').read_text().splitlines(),1):
        kind,*args=line.split()
        mark=f'line {line_no} {line}'
        if kind=='R':
            require(not q,mark)
            reg=[[None]*16 for _ in range(2)]
            pending=None
        elif kind=='W':
            cycle,offset,data=map(int,args)
            payloads.add((offset,data))
            q.append((offset,data))
        elif kind=='B':
            hc,bank,a,v=map(int,args)
            require(hc%4==1 and q and q.popleft()==(bank*16+a,v),mark)
            reg[bank][a]=v
            pending=(hc,bank)
            serviced+=1
        elif kind=='T':
            h=int(args[0])
            ctl,s,c,p,addr1m,wo,vol=map(lambda x:int(x,16),args[1:])
            require(h==ticks%64,mark)
            # The last pre-trace write may still be recorded at T0.
            if ticks==0:
                pending=None
                require(all(None not in row for row in reg),mark)
            if pending:require(pending[0]==h,mark)
            is_k_write=pending is not None and pending[1]==0
            pending=None
            expect_ctl=control[h+(0 if is_k_write else 64)]
            require(ctl==expect_ctl,mark+' control')
            # Derived schedule cross-check, independent of a second PROM read.
            slot,sub=divmod(h,4)
            latch=slot in (5,10,15)
            nominal=15
            if h in (0,24,44):nominal=7
            if is_k_write:nominal=13
            if sub==2 and not latch:nominal=14
            if sub==3:nominal=11 if latch else 13
            require(ctl==nominal,mark+' schedule')
            if h in (0,24,44):add=carry=old_msb=0
            require((add,carry,old_msb)==(s,c,p),mark+' 1L')
            require(outputs==(wo,vol),mark+' 2M')
            if sub==2 and not latch:
                # Values are from the two RAMs before writeback.
                n=reg[0][slot]+reg[1][slot]+carry
                old_msb=add>>3
                carry,add=divmod(n,16)
                overflow+=carry
                adds+=1
            elif sub==3 and not latch:
                reg[0][slot]=add
            elif sub==3:
                # Reassemble the full phase from written RAM nibbles,
                # independent of the simulated 1L previous-bit path.
                first={5:0,10:6,15:11}[slot]
                phase=sum(reg[0][x]<<(4*(x-first)) for x in range(first,slot))
                shift=4*(slot-first)-5
                index=((reg[0][slot]&7)<<5)|(phase>>shift)
                require(index==addr1m,mark+' 1M address')
                outputs=(wave[index],reg[1][slot])
                samples.append((ticks//64,slot//5-1,index,*outputs))
                used.add(index)
                strobes+=1
            ticks+=1
        elif kind=='F':
            require(tuple(int(x,16) for x in args)==outputs,mark)
            final=True
        else:raise ValueError(mark)
    require(not q and len(payloads)==512 and serviced==589,'write coverage')
    require(ticks==584*64 and adds==584*13 and strobes==584*3 and overflow>0 and final,'trace coverage')
    with (out/'output.csv').open('w',newline='',encoding='ascii') as f:
        w=csv.writer(f)
        w.writerow(['round','voice','1M_address','wave_nibble','volume_nibble'])
        w.writerows(samples)
    summary=f'writes={serviced} unique_payloads={len(payloads)} H_slots={ticks} additions={adds} carries={overflow} latches={strobes} unique_1M={len(used)}/256'
    print(summary)
    (out/'verified.txt').write_text(summary+'\n','ascii')
